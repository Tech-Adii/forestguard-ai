from dataclasses import dataclass
from math import ceil, sqrt

import numpy as np
from pyproj import Transformer
from shapely import contains_xy, transform
from shapely.geometry import Point


_equal_area = Transformer.from_crs(4326, 6933, always_xy=True)


def area_polygon(polygon) -> float:
    return transform(polygon, _equal_area.transform, interleaved=False).area / 1_000_000


def distance_km(polygon, longitude: float, latitude: float) -> float:
    """Return equal-area ground distance in kilometers from a point to a polygon (0 when inside)."""
    projected_poly = transform(polygon, _equal_area.transform, interleaved=False)
    px, py = _equal_area.transform(longitude, latitude)
    return float(projected_poly.distance(Point(px, py)) / 1000.0)


def point_distance_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Return equal-area ground distance in kilometers between two WGS84 coordinates."""
    x1, y1 = _equal_area.transform(lon1, lat1)
    x2, y2 = _equal_area.transform(lon2, lat2)
    return float(sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2) / 1000.0)


@dataclass(frozen=True)
class Grid:
    bounds: tuple[float, float, float, float]
    width: int
    height: int
    resolution: float
    hectares: np.ndarray
    mask: np.ndarray


def make_grid(polygon, target_m: float, max_pixels: int) -> Grid:
    west, south, east, north = bounds = polygon.bounds
    width_m, height_m = (east - west) * 111_320 * np.cos(np.radians((north + south) / 2)), (north - south) * 111_320
    step = max(target_m, width_m / max_pixels, height_m / max_pixels)
    width = max(3, ceil(width_m / step))
    height = max(3, ceil(height_m / step))
    longitudes = west + (np.arange(width) + .5) * (east - west) / width
    latitudes = north - (np.arange(height) + .5) * (north - south) / height
    mask = contains_xy(polygon, longitudes[None, :], latitudes[:, None])
    # Equal-area projection gives per-row area weights for this longitude/latitude grid.
    edges = np.linspace(north, south, height + 1)
    _, ys = _equal_area.transform(np.full_like(edges, west), edges)
    x0, _ = _equal_area.transform(west, south)
    x1, _ = _equal_area.transform(east, south)
    hectares = np.broadcast_to((np.abs(np.diff(ys)) * (x1 - x0) / width / 10_000)[:, None], mask.shape)
    return Grid(bounds, width, height, float(sqrt(hectares.mean() * 10_000)), hectares, mask)
