"""Official satellite and thermal-anomaly feeds."""

import csv
import hashlib
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from importlib.util import find_spec
from io import BytesIO
from math import isfinite, sqrt
from threading import Lock, Thread
from time import monotonic
from urllib.parse import quote

import httpx
import numpy as np
from PIL import Image
from pyproj import Transformer
from shapely import transform as shapely_transform
from shapely.geometry import Point, shape

from . import config
from .earth_search import SOURCE as EARTH_SEARCH_NAME, EarthSearch
from .geometry import Grid
from .raster import Frame, ProviderError
from .schemas import Alert, Area, FireCluster, FireInsights, PolygonInput, ProviderState, ProviderStatus, ReserveRisk, Scene
from .study_areas import AREAS, rectangle

CDSE_NAME = "Copernicus Sentinel-2 L2A · Sentinel Hub"
FIRMS_NAME = "NASA FIRMS · VIIRS NOAA-20"
FIRMS_BASE = "https://firms.modaps.eosdis.nasa.gov"
FIRMS_PUBLIC = f"{FIRMS_BASE}/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_24h.csv"
HUB = "https://sh.dataspace.copernicus.eu"
TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
FIRE_WINDOW_HOURS = 24
FIRE_CACHE_SECONDS = 300
FIRE_STALE_SECONDS = 3600
STUDY_EXTENTS = [(area.region, shape(area.geometry.model_dump())) for area in AREAS]
EVALSCRIPT = """//VERSION=3
function setup() {
  return {
    input: [{bands: ["B04", "B08", "SCL", "dataMask"], units: ["REFLECTANCE", "REFLECTANCE", "DN", "DN"]}],
    output: {bands: 1, sampleType: "FLOAT32"}
  };
}
function evaluatePixel(s) {
  const sum = s.B08 + s.B04;
  const clear = s.SCL === 4 || s.SCL === 5;
  return [s.dataMask && clear && sum > 0.000001 ? (s.B08 - s.B04) / sum : -9999];
}"""


class CDSERaster:
    source = CDSE_NAME
    analysis_note = "Sentinel Hub processed each selected UTC day. Catalog scene IDs show the selected candidate tiles. The service can mosaic same-day imagery."

    def pair(self, grid: Grid, baseline: date, comparison: date) -> tuple[Frame, Frame]:
        try:
            with httpx.Client(timeout=httpx.Timeout(18, connect=5)) as client:
                token = client.post(TOKEN_URL, data={
                    "grant_type": "client_credentials", "client_id": config.CDSE_CLIENT_ID,
                    "client_secret": config.CDSE_CLIENT_SECRET,
                }).raise_for_status().json()["access_token"]
                client.headers["Authorization"] = f"Bearer {token}"
                first = self._scene(client, grid, baseline)
                second = self._scene(client, grid, comparison)
                if first.acquired_at.date() >= second.acquired_at.date():
                    raise ProviderError("The satellite scenes overlap in date. Choose dates farther apart.")
                return self._frame(client, grid, first), self._frame(client, grid, second)
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            message = {
                401: "Copernicus rejected the OAuth credentials.",
                403: "Copernicus denied access to the Sentinel Hub service.",
                429: "The Copernicus processing quota or rate limit was reached.",
            }.get(status, f"Copernicus returned HTTP {status}.")
            raise ProviderError(message) from None
        except httpx.RequestError:
            raise ProviderError("Copernicus could not be reached. Check the internet connection and try again.") from None
        except (KeyError, TypeError, ValueError, OSError):
            raise ProviderError("Copernicus returned unexpected scene metadata or raster content.") from None

    def _scene(self, client: httpx.Client, grid: Grid, target: date) -> Scene:
        start = target - timedelta(days=10)
        end = min(target + timedelta(days=10), datetime.now(timezone.utc).date())
        response = client.post(f"{HUB}/catalog/v1/search", json={
            "bbox": grid.bounds, "collections": ["sentinel-2-l2a"],
            "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
            "filter": "eo:cloud_cover <= 35", "filter-lang": "cql2-text", "limit": 50,
        }).raise_for_status().json()
        scenes = [Scene(id=feature["id"], acquired_at=feature["properties"]["datetime"],
                        cloud_percent=feature["properties"].get("eo:cloud_cover"))
                  for feature in response["features"]]
        if not scenes:
            raise ProviderError(f"No Sentinel-2 scene with at most 35% tile cloud cover was found within 10 days of {target}.")
        return min(scenes, key=lambda scene: (
            abs((scene.acquired_at.date() - target).days), scene.cloud_percent if scene.cloud_percent is not None else 100
        ))

    def _frame(self, client: httpx.Client, grid: Grid, scene: Scene) -> Frame:
        day = scene.acquired_at.date()
        response = client.post(f"{HUB}/process/v1", json={
            "input": {
                "bounds": {"bbox": grid.bounds, "properties": {"crs": "http://www.opengis.net/def/crs/OGC/1.3/CRS84"}},
                "data": [{
                    "type": "sentinel-2-l2a",
                    "dataFilter": {"timeRange": {"from": f"{day}T00:00:00Z", "to": f"{day}T23:59:59Z"},
                                   "maxCloudCoverage": 35, "mosaickingOrder": "leastCC"},
                    "processing": {"upsampling": "NEAREST", "downsampling": "NEAREST"},
                }],
            },
            "output": {"width": grid.width, "height": grid.height,
                       "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]},
            "evalscript": EVALSCRIPT,
        }).raise_for_status()
        with Image.open(BytesIO(response.content), formats=["TIFF"]) as image:
            if image.mode != "F" or image.size != (grid.width, grid.height):
                raise ProviderError("Copernicus returned a raster with unexpected format or dimensions.")
            ndvi = np.asarray(image)
        return Frame(ndvi, (ndvi >= -1) & (ndvi <= 1), scene)


def satellite_provider():
    return CDSERaster() if config.CDSE_CLIENT_ID and config.CDSE_CLIENT_SECRET else EarthSearch()


def statuses() -> ProviderStatus:
    satellite = satellite_provider()
    using_cdse = isinstance(satellite, CDSERaster)
    rasterio_installed = find_spec("rasterio") is not None
    satellite_note = ("Sentinel Hub OAuth configured. Actual acquisition dates appear after analysis." if using_cdse else
                      "Public Sentinel-2 catalog and imagery. Enable Copernicus OAuth if Windows blocks Rasterio." if rasterio_installed else
                      "Install backend/requirements-live.txt for the public satellite route, or configure Copernicus OAuth.")
    return ProviderStatus(
        satellite=ProviderState(source=satellite.source, configured=using_cdse or rasterio_installed, note=satellite_note),
        fires=ProviderState(source=FIRMS_NAME, configured=True,
                            note="Rolling 24-hour window. The feed is refreshed on demand and cached for five minutes."),
    )


@dataclass(frozen=True)
class FireFeed:
    items: list[Alert]
    fetched_at: datetime | None
    status: str = "current"
    note: str | None = None


def in_bounds(longitude, latitude):
    west, south, east, north = config.FIRMS_BBOX
    return west <= longitude <= east and south <= latitude <= north


def study_region(longitude, latitude):
    point = Point(longitude, latitude)
    return next((region for region, polygon in STUDY_EXTENTS if polygon.covers(point)), "Western Ghats region")


def parse_fires(content, now):
    reader = csv.DictReader(content)
    required = {"latitude", "longitude", "acq_date", "acq_time", "confidence"}
    if not required.issubset({field.strip("\ufeff") for field in reader.fieldnames or []}):
        raise ProviderError("NASA FIRMS returned an invalid fire feed.")
    reader.fieldnames = [field.strip("\ufeff") for field in reader.fieldnames]
    oldest = now - timedelta(hours=FIRE_WINDOW_HOURS)
    detections = {}
    malformed = 0
    for row in reader:
        try:
            latitude, longitude = float(row["latitude"]), float(row["longitude"])
            if not in_bounds(longitude, latitude):
                continue
            stamp = datetime.strptime(row["acq_date"] + row["acq_time"].zfill(4), "%Y-%m-%d%H%M").replace(tzinfo=timezone.utc)
            if not oldest <= stamp <= now:
                continue
            confidence = {"h": "High", "n": "Nominal", "l": "Low"}.get(row["confidence"].lower())
            frp = float(row["frp"]) if row.get("frp") else None
            if frp is not None and (not isfinite(frp) or frp < 0):
                frp = None
        except (AttributeError, KeyError, TypeError, ValueError):
            malformed += 1
            continue
        key = hashlib.sha256(f"{stamp}:{latitude}:{longitude}".encode()).hexdigest()[:20]
        detections[key] = Alert(
            id=key, title="Thermal hotspot", region=study_region(longitude, latitude), type="fire",
            severity={"High": "high", "Low": "low"}.get(confidence, "medium"), confidence=confidence,
            timestamp=stamp, latitude=latitude, longitude=longitude, source=FIRMS_NAME, mode="live",
            frp_mw=frp, description="VIIRS detected a thermal anomaly. Other heat sources can also produce hotspots.",
        )
    if malformed:
        raise ProviderError("NASA FIRMS returned unreadable detection records.")
    return sorted(detections.values(), key=lambda item: item.timestamp, reverse=True)


def fetch_fires():
    urls = [FIRMS_PUBLIC]
    if config.NASA_FIRMS_MAP_KEY:
        key = quote(config.NASA_FIRMS_MAP_KEY, safe="")
        bbox = ",".join(map(str, config.FIRMS_BBOX))
        urls.insert(0, f"{FIRMS_BASE}/api/area/csv/{key}/VIIRS_NOAA20_NRT/{bbox}/2")
    for url in urls:
        try:
            with httpx.stream("GET", url, timeout=httpx.Timeout(12, connect=4)) as response:
                response.raise_for_status()
                lines = response.iter_lines()
                # The global 24-hour file is streamed and filtered to the configured region.
                now = datetime.now(timezone.utc)
                return FireFeed(parse_fires(lines, now), now)
        except (httpx.HTTPError, ProviderError):
            continue
    raise ProviderError("NASA FIRMS is unavailable. Check the internet connection or try again later.")


_fire_lock = Lock()
_fire_cache: tuple[float, FireFeed] | None = None
_last_fire_success: tuple[float, FireFeed] | None = None


def fire_feed() -> FireFeed:
    global _fire_cache, _last_fire_success
    with _fire_lock:
        now = monotonic()
        if _fire_cache and now - _fire_cache[0] < (FIRE_CACHE_SECONDS if _fire_cache[1].status == "current" else 60):
            return _fire_cache[1]
        try:
            feed = fetch_fires()
            _last_fire_success = (monotonic(), feed)
        except ProviderError as exc:
            if _last_fire_success and now - _last_fire_success[0] < FIRE_STALE_SECONDS:
                previous = _last_fire_success[1]
                cutoff = datetime.now(timezone.utc) - timedelta(hours=FIRE_WINDOW_HOURS)
                feed = replace(previous, items=[item for item in previous.items if item.timestamp >= cutoff],
                               status="stale", note="NASA FIRMS refresh failed. Showing the last successful download.")
            else:
                feed = FireFeed([], None, "unavailable", str(exc))
        _fire_cache = (monotonic(), feed)
        return feed


_equal_area_proj = Transformer.from_crs(4326, 6933, always_xy=True)


def warm_fire_cache() -> None:
    """Pre-warm the NASA FIRMS cache in the background without blocking startup."""
    def _run():
        try:
            fire_feed()
        except ProviderError:
            pass

    Thread(target=_run, name="firms-warmup", daemon=True).start()


def _cluster_severity(items: list[Alert], max_frp: float | None) -> str:
    if any(item.severity == "high" for item in items) or len(items) >= 3 or (max_frp is not None and max_frp >= 25):
        return "high"
    if any(item.severity == "medium" for item in items):
        return "medium"
    return "low"


def build_fire_insights(feed: FireFeed, areas: list[tuple[Area, bool]], radius_km: float = 5.0) -> FireInsights:
    """Cluster active FIRMS hotspots and score proximity risk across monitored reserves."""
    items = [item for item in feed.items if item.type == "fire"]
    projected_points = [_equal_area_proj.transform(item.longitude, item.latitude) for item in items]
    projected_areas = [
        (area, is_custom, shapely_transform(shape(area.geometry.model_dump()), _equal_area_proj.transform, interleaved=False))
        for area, is_custom in areas
    ]

    groups: list[dict] = []
    for item, (px, py) in zip(items, projected_points):
        matched = None
        for group in groups:
            if sqrt((px - group["cx"]) ** 2 + (py - group["cy"]) ** 2) / 1000.0 <= radius_km:
                matched = group
                break
        if matched is None:
            groups.append({"items": [item], "xs": [px], "ys": [py], "cx": px, "cy": py})
        else:
            matched["items"].append(item)
            matched["xs"].append(px)
            matched["ys"].append(py)
            matched["cx"] = sum(matched["xs"]) / len(matched["xs"])
            matched["cy"] = sum(matched["ys"]) / len(matched["ys"])

    clusters: list[FireCluster] = []
    for group in groups:
        members = group["items"]
        lon = sum(m.longitude for m in members) / len(members)
        lat = sum(m.latitude for m in members) / len(members)
        frps = [m.frp_mw for m in members if m.frp_mw is not None]
        max_frp = round(max(frps), 1) if frps else None
        avg_frp = round(sum(frps) / len(frps), 1) if frps else None
        nearest_name = "Western Ghats region"
        nearest_dist = 0.0
        if projected_areas:
            center_pt = Point(group["cx"], group["cy"])
            nearest_name, nearest_dist = min(
                ((area.name, poly.distance(center_pt) / 1000.0) for area, _, poly in projected_areas),
                key=lambda pair: pair[1],
            )
        pad = 0.03
        west, east = max(-179.9, round(lon - pad, 5)), min(179.9, round(lon + pad, 5))
        south, north = max(-79.9, round(lat - pad, 5)), min(83.9, round(lat + pad, 5))
        clusters.append(FireCluster(
            id=f"cluster-{members[0].id}",
            latitude=round(lat, 5),
            longitude=round(lon, 5),
            count=len(members),
            severity=_cluster_severity(members, max_frp),
            max_frp_mw=max_frp,
            avg_frp_mw=avg_frp,
            earliest_at=min(m.timestamp for m in members),
            latest_at=max(m.timestamp for m in members),
            nearest_area=nearest_name,
            nearest_distance_km=round(nearest_dist, 2),
            suggested_geometry=PolygonInput(**rectangle(west, south, east, north)),
        ))

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    clusters.sort(key=lambda c: (severity_rank[c.severity], -c.count, -(c.max_frp_mw or 0), -c.latest_at.timestamp()))

    risks: list[ReserveRisk] = []
    for area, is_custom, poly in projected_areas:
        distances = [poly.distance(Point(px, py)) / 1000.0 for px, py in projected_points]
        inside = sum(1 for d in distances if d <= 1e-6)
        within_10 = sum(1 for d in distances if d <= 10.0)
        within_25 = sum(1 for d in distances if d <= 25.0)
        nearby_frps = [item.frp_mw for item, d in zip(items, distances) if d <= 25.0 and item.frp_mw is not None]
        nearest = round(min(distances), 2) if distances else None
        level = "critical" if inside > 0 else "elevated" if within_10 > 0 else "watch" if within_25 > 0 else "clear"
        risks.append(ReserveRisk(
            id=area.id,
            name=area.name,
            region=area.region,
            is_custom=is_custom,
            risk_level=level,
            fires_inside=inside,
            fires_within_10km=within_10,
            fires_within_25km=within_25,
            nearest_fire_km=nearest,
            max_frp_mw=round(max(nearby_frps), 1) if nearby_frps else None,
            geometry=area.geometry,
        ))

    risk_rank = {"critical": 0, "elevated": 1, "watch": 2, "clear": 3}
    risks.sort(key=lambda r: (risk_rank[r.risk_level], r.nearest_fire_km if r.nearest_fire_km is not None else 99999.0))

    all_frps = [item.frp_mw for item in items if item.frp_mw is not None]
    return FireInsights(
        total_fires=len(items),
        high_severity_count=sum(1 for item in items if item.severity == "high"),
        peak_frp_mw=round(max(all_frps), 1) if all_frps else None,
        feed_status=feed.status,
        data_at=feed.fetched_at,
        note=feed.note,
        clusters=clusters[:25],
        reserve_risks=risks,
    )

