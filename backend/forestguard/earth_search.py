"""Public Sentinel-2 L2A catalog and windowed Cloud Optimized GeoTIFF reads."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlsplit

import httpx
import numpy as np
from shapely.geometry import box, shape

from .geometry import Grid
from .raster import Frame, ProviderError, normalized_difference, vegetation_index
from .schemas import Scene

SOURCE = "Copernicus Sentinel-2 L2A · Element 84 Earth Search"
CATALOG = "https://earth-search.aws.element84.com/v1/search"
COG_HOSTS = {"sentinel-cogs.s3.us-west-2.amazonaws.com", "sentinel-cogs.s3.amazonaws.com",
             "sentinel-cogs.s3-us-west-2.amazonaws.com"}
BANDS = ("red", "nir", "scl")
OPTIONAL_BANDS = ("swir16", "swir22", "green", "blue")


def asset_url(asset):
    href = urlsplit(asset["href"])
    if (href.scheme != "https" or href.netloc not in COG_HOSTS or not href.path.startswith("/sentinel-s2-l2a-cogs/")
            or not href.path.endswith(".tif") or href.query or href.fragment):
        raise ProviderError("Earth Search returned an unsupported Sentinel-2 raster URL.")
    return href.geturl()


def scene_metadata(feature):
    props = feature["properties"]
    return Scene(id=feature["id"], acquired_at=props["datetime"], cloud_percent=props.get("eo:cloud_cover"))


def select_scenes(features, grid, target):
    extent = box(*grid.bounds)
    candidates = []
    for feature in features:
        properties = feature["properties"]
        cloud = properties.get("eo:cloud_cover")
        if cloud is None or not 0 <= cloud <= 35:
            continue
        if not all(band in feature["assets"] for band in BANDS):
            continue
        if shape(feature["geometry"]).intersection(extent).area < extent.area * .98:
            continue
        candidates.append(feature)
    return sorted(candidates, key=lambda item: (
        abs((scene_metadata(item).acquired_at.date() - target).days),
        item["properties"]["eo:cloud_cover"], item["id"],
    ))


class EarthSearch:
    source = SOURCE
    analysis_note = "Each observation uses its selected public Sentinel-2 tile. Reflectance scaling and offsets come from its catalog metadata."

    def pair(self, grid: Grid, baseline: date, comparison: date) -> tuple[Frame, Frame]:
        try:
            import rasterio
        except (ImportError, OSError) as exc:
            raise ProviderError("Public Sentinel-2 processing needs Rasterio. This machine could not load it. Configure Copernicus OAuth to use the Windows-compatible processing route.") from exc

        try:
            with httpx.Client(timeout=httpx.Timeout(14, connect=5)) as client:
                before = self._search(client, grid, baseline)
                after = self._search(client, grid, comparison)
            pairs = [(first, second) for first in before for second in after
                     if scene_metadata(first).acquired_at.date() < scene_metadata(second).acquired_at.date()]
            if not pairs:
                raise ProviderError("The available Sentinel-2 scenes overlap in date. Choose dates farther apart.")
            first, second = min(pairs, key=lambda pair: (
                abs((scene_metadata(pair[0]).acquired_at.date() - baseline).days)
                + abs((scene_metadata(pair[1]).acquired_at.date() - comparison).days),
                sum(item["properties"]["eo:cloud_cover"] for item in pair),
            ))
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30",
                              GDAL_HTTP_CONNECTTIMEOUT="8", GDAL_HTTP_MAX_RETRY="3", GDAL_HTTP_RETRY_DELAY="1",
                              CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
                return self._frame(rasterio, grid, first), self._frame(rasterio, grid, second)
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Earth Search returned HTTP {exc.response.status_code}. Try again later.") from None
        except httpx.RequestError:
            raise ProviderError("Earth Search is unreachable. Check the internet connection and try again.") from None
        except (KeyError, ValueError, TypeError, rasterio.errors.RasterioError, OSError):
            raise ProviderError("The public Sentinel-2 catalog or raster could not be read. Try again later or choose a smaller area.") from None

    def _search(self, client, grid, target):
        start = datetime.combine(target - timedelta(days=10), time.min, timezone.utc)
        end = datetime.combine(min(target + timedelta(days=10), datetime.now(timezone.utc).date()), time.max, timezone.utc)
        response = client.post(CATALOG, json={
            "collections": ["sentinel-2-l2a"],
            "datetime": f"{start.isoformat()}/{end.isoformat()}",
            "bbox": grid.bounds,
            "limit": 100,
        }).raise_for_status().json()
        candidates = select_scenes(response["features"], grid, target)
        if not candidates:
            raise ProviderError(f"No Sentinel-2 tile covering this area with at most 35% cloud cover was found near {target}. Try a smaller polygon or a different date.")
        return candidates

    def _frame(self, rasterio, grid, feature):
        from rasterio.enums import Resampling
        from rasterio.transform import from_bounds
        from rasterio.vrt import WarpedVRT

        transform = from_bounds(*grid.bounds, grid.width, grid.height)
        requested = list(BANDS) + [band for band in OPTIONAL_BANDS if band in feature["assets"]]

        def read_band(band):
            asset = feature["assets"][band]
            last_exc = None
            for attempt in range(2):
                try:
                    with rasterio.open(asset_url(asset)) as source:
                        with WarpedVRT(source, crs="EPSG:4326", transform=transform, width=grid.width,
                                       height=grid.height, resampling=Resampling.nearest,
                                       src_nodata=0, nodata=0) as projected:
                            values = projected.read(1, masked=True).astype("float64").filled(np.nan)
                    if band != "scl":
                        metadata = asset["raster:bands"][0]
                        values = np.maximum(values * metadata["scale"] + metadata.get("offset", 0), 0)
                    return band, values
                except (rasterio.errors.RasterioError, OSError) as exc:
                    last_exc = exc
            if band in OPTIONAL_BANDS:
                return band, None
            raise last_exc

        with ThreadPoolExecutor(max_workers=2) as pool:
            layers = {band: values for band, values in pool.map(read_band, requested) if values is not None}

        ndvi = vegetation_index(layers["red"], layers["nir"])
        nbr = normalized_difference(layers["nir"], layers["swir22"]) if "swir22" in layers else None
        ndmi = normalized_difference(layers["nir"], layers["swir16"]) if "swir16" in layers else None
        rgb = None
        if "green" in layers and "blue" in layers:
            colors = np.nan_to_num(np.stack([layers[band] for band in ("red", "green", "blue")], axis=-1))
            rgb = (np.sqrt(np.clip(colors / .30, 0, 1)) * 255).astype(np.uint8)
        return Frame(ndvi, np.isin(layers["scl"], [4, 5]), scene_metadata(feature), nbr=nbr, ndmi=ndmi,
                     scl=layers["scl"], rgb=rgb)

