"""Read ESA WorldCover tree-cover classes on the Sentinel-2 analysis grid."""

from itertools import product
from math import ceil, floor

import numpy as np

SOURCE = "ESA WorldCover 2021 v200"
REFERENCE_URL = "https://esa-worldcover.org/en/data-access"
TILE_URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"


def tile_ids(bounds):
    west, south, east, north = bounds
    for lat, lon in product(range(floor(south / 3) * 3, ceil(north / 3) * 3, 3),
                            range(floor(west / 3) * 3, ceil(east / 3) * 3, 3)):
        yield f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"


def read_classes(grid):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT

    classes = np.zeros((grid.height, grid.width), dtype=np.uint8)
    transform = from_bounds(*grid.bounds, grid.width, grid.height)
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="12",
                      GDAL_HTTP_CONNECTTIMEOUT="5", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
        for tile in tile_ids(grid.bounds):
            with rasterio.open(TILE_URL.format(tile=tile)) as source:
                with WarpedVRT(source, crs="EPSG:4326", transform=transform, width=grid.width, height=grid.height,
                               resampling=Resampling.nearest, src_nodata=0, nodata=0) as aligned:
                    values = aligned.read(1)
                    np.copyto(classes, values, where=values != 0)
    return classes


def load_reference(grid, baseline_date):
    if baseline_date.year < 2021:
        return None, "The baseline predates the 2021 tree-cover reference."
    try:
        classes = read_classes(grid)
    except (ImportError, OSError, RuntimeError, ValueError):
        return None, "The ESA WorldCover layer could not be loaded for this area."
    if not np.any(grid.mask & (classes != 0)):
        return None, "The reference has no classified pixels in this boundary."
    return classes, None
