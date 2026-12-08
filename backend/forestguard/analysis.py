from datetime import datetime, timezone

from shapely.geometry import shape

from .config import FIRMS_BBOX
from .geometry import area_polygon, distance_km, make_grid
from .providers import fire_feed, satellite_provider
from .raster import CoverageError, ProviderError, compute
from .worldcover import load_reference

LIMITATIONS = [
    "Fire, harvest, plantation cycles, drought and seasonal changes can produce similar signals. Verify persistence with a third image or field evidence.",
    "The 2021 tree-cover map can miss later tree growth and may include plantations. Baseline greenness is a satellite proxy for canopy.",
    "Cloud, shadows, water and other excluded pixels reduce the observable area. Loss may exist in unobserved areas.",
    "Grid cells use center-in-boundary sampling and latitude-adjusted areas. Larger boundaries use coarser cells, which can miss small or narrow clearings.",
]


def _fire_context(polygon, feed_fn=fire_feed) -> dict:
    """Summarize live 24-hour NASA FIRMS thermal proximity relative to the analyzed polygon."""
    try:
        feed = feed_fn()
    except ProviderError:
        return {"status": "unavailable", "note": "NASA FIRMS live fire feed could not be reached during analysis."}
    if feed.status == "unavailable" or not feed.fetched_at:
        return {"status": "unavailable", "note": feed.note or "NASA FIRMS live fire feed is unavailable."}
    fires = [item for item in feed.items if item.type == "fire"]
    if not fires:
        return {
            "status": feed.status, "fetched_at": feed.fetched_at.isoformat(),
            "fires_inside": 0, "fires_within_10km": 0, "fires_within_25km": 0,
            "nearest_fire_km": None, "max_frp_mw": None,
            "summary": "No active NASA FIRMS thermal hotspots were detected near this boundary in the past 24 hours.",
        }
    distances = [distance_km(polygon, item.longitude, item.latitude) for item in fires]
    inside = sum(1 for d in distances if d <= 1e-6)
    within_10 = sum(1 for d in distances if d <= 10.0)
    within_25 = sum(1 for d in distances if d <= 25.0)
    nearby_frp = [item.frp_mw for item, d in zip(fires, distances) if d <= 25.0 and item.frp_mw is not None]
    nearest = round(min(distances), 2)
    max_frp = round(max(nearby_frp), 1) if nearby_frp else None
    if inside > 0:
        summary = f"Active alert: {inside} NASA thermal hotspot(s) currently inside this study boundary."
    elif within_10 > 0:
        summary = f"Elevated fire alert: {within_10} hotspot(s) within 10 km (nearest {nearest} km away)."
    elif within_25 > 0:
        summary = f"Watch notice: {within_25} hotspot(s) within 25 km (nearest {nearest} km away)."
    else:
        summary = f"Clear nearby: nearest active NASA hotspot in the monitoring region is {nearest} km away."
    return {
        "status": feed.status,
        "fetched_at": feed.fetched_at.astimezone(timezone.utc).isoformat() if isinstance(feed.fetched_at, datetime) else str(feed.fetched_at),
        "fires_inside": inside,
        "fires_within_10km": within_10,
        "fires_within_25km": within_25,
        "nearest_fire_km": nearest,
        "max_frp_mw": max_frp,
        "summary": summary,
    }


def analyze(request, fire_provider=fire_feed):
    polygon = shape(request.geometry.model_dump())
    grid = make_grid(polygon, 10, 512)
    if not grid.mask.any():
        raise CoverageError("The polygon is too thin for the processing grid. Draw a wider area.")
    provider = satellite_provider()
    first, second = provider.pair(grid, request.baseline_date, request.comparison_date)
    classes, reference_note = load_reference(grid, first.scene.acquired_at.date())
    payload = build_result(request, grid, first, second, classes, reference_note, provider.source, provider.analysis_note)
    west, south, east, north = grid.bounds
    fw, fs, fe, fn = FIRMS_BBOX
    if fw <= west and fs <= south and east <= fe and north <= fn:
        payload["fire_context"] = _fire_context(polygon, fire_provider)
    return payload


def build_result(request, grid, first, second, classes, reference_note, source, note, mode="live"):
    result = compute(grid, first, second, threshold=request.threshold, baseline_min=request.baseline_min_ndvi,
                     minimum_patch_ha=request.minimum_patch_ha, classes=classes, reference_note=reference_note)
    for field in ("health_score", "carbon_tco2e_min", "carbon_tco2e_max", "driver_summary"):
        result.pop(field, None)
    screen = result["screening"]
    label = "Possible tree-cover loss" if screen["kind"] == "possible_tree_cover_loss" else "Vegetation decrease"
    result["plain_summary"] = {
        "headline": f"{label} covers {screen['affected_ha']:.2f} hectares across {screen['patch_count']} patches.",
        "story": f"The two acquisitions share {result['coverage_percent']:.2f}% usable coverage of the raster study area.",
        "bullets": [f"Patches smaller than {screen['minimum_patch_ha']:.2f} hectares were excluded."],
    }
    result["recommendations"] = [
        "Inspect the ranked patches and compare the two acquisitions.",
        "Check a third same-season acquisition or higher-resolution imagery for persistence.",
        "Record field or image evidence with the patch review.",
    ]
    days_between = (second.scene.acquired_at.date() - first.scene.acquired_at.date()).days
    return {
        **request.model_dump(mode="json"),
        **result,
        "mode": mode, "source": source, "note": note,
        "method": f"Sentinel-2 paired NDVI screening ({days_between} days between acquisitions)",
        "area_km2": round(area_polygon(shape(request.geometry.model_dump())), 6),
        "baseline_scene": first.scene.model_dump(mode="json"),
        "comparison_scene": second.scene.model_dump(mode="json"),
        "resolution_m": round(grid.resolution, 2),
        "bounds": grid.bounds, "limitations": LIMITATIONS,
    }

