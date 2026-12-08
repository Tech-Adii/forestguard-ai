"""Provider-independent NDVI, dNBR burn severity, NDMI moisture, and map preview rendering."""

import base64
from dataclasses import dataclass
from functools import partial
from io import BytesIO
from heapq import nlargest
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image
from shapely import union_all
from shapely.geometry import box, mapping
from shapely.geometry.polygon import orient
from shapely.geometry import MultiPolygon

if TYPE_CHECKING:
    from .schemas import Scene

THRESHOLD = .20
BASELINE_MIN = .50
MOISTURE_DROP_THRESHOLD = .15
_NDVI_STOPS = np.array([0, .30, .55, .78, 1])
_NDVI_PALETTE = np.array([[225, 176, 96], [180, 149, 91], [105, 142, 78], [43, 94, 63], [18, 54, 45]])
_BURN_STOPS = np.array([-.2, .10, .27, .44, .66, 1.2])
_BURN_PALETTE = np.array([[56, 128, 86], [234, 217, 134], [243, 183, 63], [230, 108, 41], [180, 35, 35], [118, 16, 46]])
_NDMI_STOPS = np.array([-.4, -.1, .1, .3, .6])
_NDMI_PALETTE = np.array([[186, 106, 52], [224, 178, 106], [148, 189, 146], [56, 145, 138], [16, 86, 106]])


class ProviderError(Exception):
    pass


class CoverageError(ProviderError):
    pass


@dataclass(frozen=True)
class Frame:
    ndvi: np.ndarray
    valid: np.ndarray
    scene: "Scene"
    nbr: np.ndarray | None = None
    ndmi: np.ndarray | None = None
    scl: np.ndarray | None = None
    rgb: np.ndarray | None = None


def normalized_difference(band_a, band_b):
    """Compute (band_a - band_b) / (band_a + band_b) safely, returning NaN where denominator <= 1e-6."""
    total = band_a + band_b
    return np.divide(band_a - band_b, total, out=np.full(total.shape, np.nan), where=total > 1e-6)


def vegetation_index(red, nir):
    return normalized_difference(nir, red)


def preview_rows(grid):
    """Nearest source rows when an EPSG:4326 raster is displayed in Web Mercator."""
    if not hasattr(grid, "bounds"):
        return slice(None)
    _, south, _, north = grid.bounds
    upper, lower = np.arcsinh(np.tan(np.radians([north, south])))
    projected = upper + (np.arange(grid.height) + .5) * (lower - upper) / grid.height
    latitudes = np.degrees(np.arctan(np.sinh(projected)))
    return np.clip(((north - latitudes) * grid.height / (north - south)).astype(int), 0, grid.height - 1)


def encode_preview(colors, visible, rows):
    image = Image.fromarray(np.dstack((colors.astype(np.uint8), visible.astype(np.uint8) * 235))[rows])
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def colorize(values, visible, highlight=None, missing=None, stops=_NDVI_STOPS, palette=_NDVI_PALETTE,
             highlight_color=(245, 145, 59), rows=slice(None)):
    colors = np.stack([np.interp(np.nan_to_num(values), stops, palette[:, band]) for band in range(3)], axis=-1)
    if highlight is not None:
        colors[highlight] = list(highlight_color)
    if missing is not None:
        colors[missing] = [121, 130, 133]
        visible = visible | missing
    return encode_preview(colors, visible, rows)


def _canopy_distribution(values: np.ndarray, valid: np.ndarray, weights: np.ndarray) -> dict[str, float]:
    """Summarize clear-land area in hectares across four NDVI canopy density classes."""
    return {
        "dense_ha": round(float(weights[valid & (values >= .65)].sum()), 2),
        "moderate_ha": round(float(weights[valid & (values >= .45) & (values < .65)].sum()), 2),
        "sparse_ha": round(float(weights[valid & (values >= .25) & (values < .45)].sum()), 2),
        "bare_or_water_ha": round(float(weights[valid & (values < .25)].sum()), 2),
    }


def _driver_assessment(loss_pct: float, gain_pct: float, mean_dnbr: float | None, burn_km2: float | None,
                       loss_km2: float, moisture_stress_km2: float | None, valid_km2: float) -> dict[str, str]:
    """Classify the dominant spectral signal into an educational screening assessment."""
    if burn_km2 is not None and mean_dnbr is not None and burn_km2 >= max(loss_km2 * .35, .01) and mean_dnbr >= .15:
        return {
            "category": "burn_scar",
            "label": "Burn scar / fire signature",
            "summary": "Elevated dNBR paired with canopy NDVI decline aligns with post-fire burn scarring. Cross-check thermal alerts and field records.",
        }
    if loss_pct >= 3.0:
        return {
            "category": "canopy_clearing",
            "label": "Canopy thinning or clearing",
            "summary": "Noticeable NDVI reduction without a strong high-severity burn signal can indicate clearing, logging, agricultural harvest, or seasonal leaf-off.",
        }
    if moisture_stress_km2 is not None and valid_km2 > 0 and (moisture_stress_km2 / valid_km2) >= .12:
        return {
            "category": "moisture_stress",
            "label": "Canopy moisture stress",
            "summary": "SWIR moisture index (NDMI) declined across a meaningful portion of the canopy, indicating drying or drought stress that elevates fire susceptibility.",
        }
    if gain_pct > loss_pct and gain_pct >= 2.5:
        return {
            "category": "recovery",
            "label": "Vegetation regrowth / greening",
            "summary": "Net positive NDVI shift indicates post-disturbance regeneration, seasonal monsoon greening, or plantation canopy growth.",
        }
    return {
        "category": "stable",
        "label": "Largely stable canopy",
        "summary": "Most overlapping clear-land pixels remained within normal variation under the selected screening thresholds.",
    }


def _patch_metrics(mask: np.ndarray, weights: np.ndarray, drop_values: np.ndarray | None = None,
                   grid_bounds: tuple[float, float, float, float] | None = None,
                   components: list | None = None) -> dict:
    """Compute contiguous disturbance patch count, largest patch area, and peak disturbance coordinates."""
    if not mask.any():
        return {"patch_count": 0, "largest_patch_ha": 0.0, "pattern": "None", "peak_lat": None, "peak_lon": None}
    h, w = mask.shape
    flat_mask = mask.ravel()
    flat_weights = weights.ravel()
    visited = np.zeros(flat_mask.size, dtype=bool)
    patch_areas: list[float] = []

    for start in np.flatnonzero(flat_mask):
        if visited[start]:
            continue
        visited[start] = True
        stack = [int(start)]
        cells = []
        area_ha = 0.0
        while stack:
            cur = stack.pop()
            if components is not None:
                cells.append(cur)
            area_ha += float(flat_weights[cur])
            r, c = divmod(cur, w)
            if r > 0:
                nxt = cur - w
                if flat_mask[nxt] and not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
            if r + 1 < h:
                nxt = cur + w
                if flat_mask[nxt] and not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
            if c > 0:
                nxt = cur - 1
                if flat_mask[nxt] and not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
            if c + 1 < w:
                nxt = cur + 1
                if flat_mask[nxt] and not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
        patch_areas.append(area_ha)
        if components is not None:
            components.append((area_ha, cells))

    largest = max(patch_areas)
    total = sum(patch_areas)
    ratio = largest / total if total > 0 else 0.0
    if len(patch_areas) == 1 or ratio >= 0.65:
        pattern = "Concentrated zone (single dominant patch)"
    elif len(patch_areas) >= 6 and ratio < 0.35:
        pattern = "Scattered / fragmented patches across the area"
    else:
        pattern = "Mixed cluster + smaller surrounding patches"

    peak_lat = peak_lon = None
    if drop_values is not None and grid_bounds is not None:
        masked_drops = np.where(mask, drop_values, -np.inf)
        peak_idx = int(np.argmax(masked_drops))
        pr, pc = divmod(peak_idx, w)
        west, south, east, north = grid_bounds
        peak_lon = round(west + (pc + 0.5) * (east - west) / w, 5)
        peak_lat = round(north - (pr + 0.5) * (north - south) / h, 5)

    return {
        "patch_count": len(patch_areas),
        "largest_patch_ha": round(largest, 2),
        "pattern": pattern,
        "peak_lat": peak_lat,
        "peak_lon": peak_lon,
    }


def _patch_geometry(cells, grid):
    """Polygonize contiguous runs of whole analysis cells for GIS export."""
    west, south, east, north = grid.bounds
    xs = np.linspace(west, east, grid.width + 1)
    ys = np.linspace(north, south, grid.height + 1)
    cells = np.sort(cells)
    breaks = np.flatnonzero((np.diff(cells) != 1) | (cells[1:] // grid.width != cells[:-1] // grid.width)) + 1
    runs = []
    for run in np.split(cells, breaks):
        row, left = divmod(int(run[0]), grid.width)
        right = int(run[-1]) % grid.width + 1
        runs.append(box(xs[left], ys[row + 1], xs[right], ys[row]))
    geom = union_all(runs)
    if geom.geom_type == "Polygon":
        geom = orient(geom)
    else:
        geom = MultiPolygon([orient(part) for part in geom.geoms])
    point = geom.representative_point()
    return mapping(geom), point.x, point.y


def screen_forest_change(grid, first, second, vegetation_drop, valid, baseline_min, minimum_patch_ha,
                         classes, reference_note, render):
    """Screen tree-cover loss and produce consistent raster totals and ranked GIS patches."""
    weights = grid.hectares
    total_ha = float(weights[grid.mask].sum())
    valid_ha = float(weights[valid].sum())
    has_reference = classes is not None
    reference = grid.mask & (classes != 0) if has_reference else np.zeros_like(valid)
    trees = reference & (classes == 10) if has_reference else reference
    observed_trees = trees & valid
    baseline_canopy = observed_trees & (first.ndvi >= baseline_min)
    after_canopy = observed_trees & (second.ndvi >= baseline_min)
    candidate = vegetation_drop & trees & ~after_canopy if has_reference else vegetation_drop.copy()
    raw_candidate_ha = float(weights[candidate].sum())
    units = "possible_tree_cover_loss" if has_reference else "vegetation_decrease"
    components = []
    delta = first.ndvi - second.ndvi
    _patch_metrics(candidate, weights, components=components)
    kept = [(area, cells) for area, cells in components if area + 1e-9 >= minimum_patch_ha]
    retained_mask = np.zeros_like(candidate)
    for _, cells in kept:
        retained_mask.flat[cells] = True

    patches = []
    for rank, (area, cells) in enumerate(nlargest(25, kept, key=lambda part: part[0]), start=1):
        geometry, lon, lat = _patch_geometry(cells, grid)
        patches.append({
            "id": rank, "area_ha": round(area, 4), "longitude": lon, "latitude": lat,
            "mean_ndvi_drop": round(float(np.average(delta.flat[cells], weights=weights.flat[cells])), 3),
            "geometry": geometry,
        })

    loss_ha = float(weights[retained_mask].sum())
    baseline_ha = float(weights[baseline_canopy].sum())
    tree_ha = float(weights[trees].sum())
    observed_tree_ha = float(weights[observed_trees].sum())
    denominator = baseline_ha if has_reference else valid_ha
    return {
        "screening": {
            "kind": units, "method_version": "2.0",
            "reference_note": reference_note,
            "reference_coverage_percent": round(float(weights[reference].sum()) / total_ha * 100, 2) if has_reference else None,
            "grid_area_ha": round(total_ha, 4), "observed_ha": round(valid_ha, 4),
            "reference_tree_ha": round(tree_ha, 4) if has_reference else None,
            "observed_tree_ha": round(observed_tree_ha, 4) if has_reference else None,
            "tree_overlap_percent": round(observed_tree_ha / tree_ha * 100, 2) if tree_ha else None,
            "baseline_canopy_ha": round(baseline_ha, 4) if has_reference else None,
            "comparison_canopy_ha": round(float(weights[after_canopy].sum()), 4) if has_reference else None,
            "candidate_ha": round(raw_candidate_ha, 4), "affected_ha": round(loss_ha, 4),
            "affected_percent": round(loss_ha / denominator * 100, 2) if denominator else None,
            "minimum_patch_ha": minimum_patch_ha, "patch_count": len(kept),
        },
        "review_patches": patches,
        "screening_image": render(second.ndvi, valid, retained_mask, missing=grid.mask & ~valid),
    }


def _health_score(comparison_ndvi: float, loss_pct: float, gain_pct: float) -> dict:
    """Summarize overall canopy condition on a 0-100 screening scale with an intuitive grade."""
    base = max(0.0, min(100.0, (comparison_ndvi + 0.1) / 0.85 * 70.0))
    penalty = min(40.0, loss_pct * 1.1)
    bonus = min(15.0, gain_pct * 0.6)
    score = round(max(5.0, min(100.0, base + 30.0 - penalty + bonus)))
    if loss_pct >= 20:
        grade = "High impact"
    elif loss_pct >= 5:
        grade = "Moderate impact"
    elif gain_pct > loss_pct and gain_pct >= 2.5:
        grade = "Recovering"
    elif comparison_ndvi >= 0.55:
        grade = "Healthy & stable"
    else:
        grade = "Mild / seasonal shift"
    return {"score": score, "grade": grade}


def _plain_language_report(
    valid_ha: float, loss_ha: float, loss_pct: float, gain_ha: float, gain_pct: float,
    coverage_pct: float, before_ndvi: float, after_ndvi: float,
    burn_ha: float | None, moisture_ha: float | None, driver: dict[str, str], patches: dict
) -> tuple[dict, list[str]]:
    """Build a plain-English summary and tailored conservation action checklist."""
    def ndvi_word(val: float) -> str:
        if val >= 0.65:
            return "dense green forest"
        if val >= 0.45:
            return "moderate green vegetation"
        if val >= 0.25:
            return "sparse vegetation or shrubland"
        return "bare soil, water, or sparse cover"

    football_fields = max(1, round(loss_ha / 0.714)) if loss_ha >= 0.35 else 0
    scale_note = f" (roughly {football_fields:,} standard football fields)" if football_fields else ""

    if loss_pct >= 15:
        headline = f"Major vegetation loss detected across {loss_ha:.1f} hectares ({loss_pct:.1f}% of clear land)."
    elif loss_pct >= 3:
        headline = f"Noticeable canopy decline across {loss_ha:.1f} hectares ({loss_pct:.1f}% of clear land)."
    elif gain_pct > loss_pct and gain_pct >= 2.5:
        headline = f"Positive vegetation regrowth across {gain_ha:.1f} hectares ({gain_pct:.1f}% of clear land)."
    else:
        headline = f"Vegetation remained mostly stable ({loss_ha:.1f} ha decreased, {gain_ha:.1f} ha regrew)."

    story = (
        f"Satellites had a clear, cloud-free view of {coverage_pct:.1f}% of the study area ({valid_ha:.1f} ha total clear land). "
        f"At the start, average ground cover looked like {ndvi_word(before_ndvi)} (NDVI {before_ndvi:.2f}); by the second date, "
        f"it averaged {ndvi_word(after_ndvi)} (NDVI {after_ndvi:.2f}). "
        f"About {loss_ha:.1f} hectares{scale_note} experienced a sharp drop in healthy greenery, while {gain_ha:.1f} hectares became noticeably greener."
    )
    if burn_ha is not None and burn_ha > 0:
        story += f" Infrared burn-scar detection (dNBR) flagged {burn_ha:.1f} hectares with burn damage."
    if moisture_ha is not None and moisture_ha > 0:
        story += f" Leaf moisture monitoring (NDMI) showed drier canopy conditions over {moisture_ha:.1f} hectares."

    bullets = [
        f"What changed most: {driver['label']} — {driver['summary']}",
        f"Pattern on the ground: {patches['patch_count']} affected zone(s) found; {patches['pattern'].lower()}"
        + (f", with the largest single patch measuring {patches['largest_patch_ha']:.1f} ha." if patches["patch_count"] else "."),
        f"Reliability check: {coverage_pct:.1f}% of the polygon had cloud-free overlap on both satellite dates.",
    ]

    cat = driver["category"]
    if cat == "burn_scar":
        actions = [
            f"Verify the peak impact zone near {patches['peak_lat']}, {patches['peak_lon']} with local forest staff or ground photos."
            if patches["peak_lat"] is not None else "Inspect the highlighted crimson burn zones on the map with field personnel.",
            "Prioritize soil-erosion barriers and drainage checks on high-severity burn slopes before heavy rainfall.",
            "Re-run an analysis 3 to 6 months after the fire to track natural regeneration or replanting success.",
        ]
    elif cat == "canopy_clearing":
        actions = [
            "Cross-check the amber loss zones against official forestry boundaries, plantation harvest schedules, or land-use permits.",
            "Save this boundary to your Watchlist so active NASA thermal fire alerts within 10–25 km are flagged automatically.",
            "Export the GeoJSON file for inspection inside QGIS or Google Earth alongside high-resolution imagery.",
        ]
    elif cat == "moisture_stress":
        actions = [
            "Flag this region for heightened dry-season fireline patrolling because low canopy moisture raises wildfire risk.",
            "Compare against the same calendar month in a normal rainfall year to separate drought stress from seasonal leaf-fall.",
            "Monitor the Dashboard's Reserve Fire-Risk Watch daily for nearby NASA FIRMS hotspots.",
        ]
    elif cat == "recovery":
        actions = [
            "Document the green regrowth areas in a Print/PDF or CSV report to support SDG 15 restoration tracking.",
            "Keep the area on your Watchlist during the dry season so young regenerating canopy stays protected from fire.",
            "Track a longer multi-year baseline to verify that canopy density reaches mature forest levels (NDVI ≥ 0.65).",
        ]
    else:
        actions = [
            "Keep this area saved to your Watchlist for automated 24-hour NASA FIRMS thermal proximity monitoring.",
            "Run a follow-up check at the end of the dry season or after monsoon transition to maintain a continuous time record.",
            "Use the Export tools (GeoJSON/CSV/PDF) to archive this baseline as a reference state for future comparisons.",
        ]

    return {"headline": headline, "story": story, "bullets": bullets}, actions


def compute(grid, first: Frame, second: Frame, threshold: float = THRESHOLD, baseline_min: float = BASELINE_MIN,
            *, minimum_patch_ha: float | None = None, classes=None, reference_note=None):
    before, after = first.ndvi, second.ndvi
    valid = grid.mask & first.valid & second.valid & np.isfinite(before) & np.isfinite(after)
    if not valid.any():
        raise CoverageError("The two dates have no overlapping clear-land pixels inside the area.")
    weights = grid.hectares
    coverage = weights[valid].sum() / weights[grid.mask].sum()
    if coverage < .15:
        raise CoverageError("Less than 15% of the area has overlapping clear-land pixels. Try different acquisition dates.")

    valid_ha = float(weights[valid].sum())
    valid_km2 = valid_ha / 100.0
    ndvi_drop = before - after
    drop = valid & (before >= baseline_min) & (ndvi_drop >= threshold)
    gain = valid & (before < .65) & ((after - before) >= threshold)
    confidence = "High clear-pixel coverage" if coverage >= .8 else "Moderate clear-pixel coverage" if coverage >= .5 else "Low clear-pixel coverage"
    flagged_ha = float(weights[drop].sum())
    gain_ha = float(weights[gain].sum())
    loss_km2 = round(flagged_ha / 100, 6)
    gain_km2 = round(gain_ha / 100, 6)
    loss_percent = round(flagged_ha / valid_ha * 100, 2)
    gain_percent = round(gain_ha / valid_ha * 100, 2)
    coverage_pct = round(float(coverage) * 100, 2)
    baseline_ndvi = round(float(np.average(before[valid], weights=weights[valid])), 3)
    comparison_ndvi = round(float(np.average(after[valid], weights=weights[valid])), 3)

    severity_tiers = {
        "mild_ha": round(float(weights[drop & (ndvi_drop < .30)].sum()), 2),
        "moderate_ha": round(float(weights[drop & (ndvi_drop >= .30) & (ndvi_drop < .45)].sum()), 2),
        "severe_ha": round(float(weights[drop & (ndvi_drop >= .45)].sum()), 2),
    }
    patches = _patch_metrics(drop, weights, ndvi_drop, getattr(grid, "bounds", None))

    missing = grid.mask & ~valid
    rows = preview_rows(grid)
    render = partial(colorize, rows=rows)
    output = {
        "loss_km2": loss_km2,
        "loss_percent": loss_percent,
        "gain_km2": gain_km2,
        "gain_percent": gain_percent,
        "net_change_km2": round(gain_km2 - loss_km2, 6),
        "coverage_percent": coverage_pct,
        "baseline_ndvi": baseline_ndvi,
        "comparison_ndvi": comparison_ndvi,
        "confidence": confidence,
        "before_image": render(before, valid, missing=missing),
        "after_image": render(after, valid, missing=missing),
        "change_image": render(after, drop, drop),
        "recovery_image": render(after, gain, gain, highlight_color=(34, 197, 94)),
        "canopy_classes": {
            "baseline": _canopy_distribution(before, valid, weights),
            "comparison": _canopy_distribution(after, valid, weights),
        },
        "severity_breakdown": severity_tiers,
        "patch_stats": patches,
        "health_score": _health_score(comparison_ndvi, loss_percent, gain_percent),
        # Conservative screening range (approx. 150-450 tCO2e/ha) for dense vegetation disturbance.
        "carbon_tco2e_min": round(flagged_ha * 150.0, 1) if flagged_ha > 0 else 0.0,
        "carbon_tco2e_max": round(flagged_ha * 450.0, 1) if flagged_ha > 0 else 0.0,
    }
    if first.rgb is not None and second.rgb is not None:
        output["before_rgb"] = encode_preview(first.rgb, grid.mask, rows)
        output["after_rgb"] = encode_preview(second.rgb, grid.mask, rows)

    mean_dnbr = None
    burn_affected_km2 = None
    if first.nbr is not None and second.nbr is not None:
        nbr_valid = valid & np.isfinite(first.nbr) & np.isfinite(second.nbr)
        if nbr_valid.any():
            dnbr = first.nbr - second.nbr
            burn_mask = nbr_valid & (dnbr >= .27)
            burn_affected_km2 = round(float(weights[burn_mask].sum()) / 100.0, 6)
            mean_dnbr = round(float(np.average(dnbr[nbr_valid], weights=weights[nbr_valid])), 3)
            output.update({
                "baseline_nbr": round(float(np.average(first.nbr[nbr_valid], weights=weights[nbr_valid])), 3),
                "comparison_nbr": round(float(np.average(second.nbr[nbr_valid], weights=weights[nbr_valid])), 3),
                "mean_dnbr": mean_dnbr,
                "burn_affected_km2": burn_affected_km2,
                "burn_severity": {
                    "unburned_ha": round(float(weights[nbr_valid & (dnbr < .10)].sum()), 2),
                    "low_ha": round(float(weights[nbr_valid & (dnbr >= .10) & (dnbr < .27)].sum()), 2),
                    "moderate_low_ha": round(float(weights[nbr_valid & (dnbr >= .27) & (dnbr < .44)].sum()), 2),
                    "moderate_high_ha": round(float(weights[nbr_valid & (dnbr >= .44) & (dnbr < .66)].sum()), 2),
                    "high_ha": round(float(weights[nbr_valid & (dnbr >= .66)].sum()), 2),
                },
                "burn_image": render(dnbr, nbr_valid & (dnbr >= .10), missing=grid.mask & ~nbr_valid,
                                       stops=_BURN_STOPS, palette=_BURN_PALETTE),
            })

    moisture_stress_km2 = None
    if first.ndmi is not None and second.ndmi is not None:
        ndmi_valid = valid & np.isfinite(first.ndmi) & np.isfinite(second.ndmi)
        if ndmi_valid.any():
            dndmi = first.ndmi - second.ndmi
            stress = ndmi_valid & (dndmi >= MOISTURE_DROP_THRESHOLD)
            moisture_stress_km2 = round(float(weights[stress].sum()) / 100.0, 6)
            output.update({
                "baseline_ndmi": round(float(np.average(first.ndmi[ndmi_valid], weights=weights[ndmi_valid])), 3),
                "comparison_ndmi": round(float(np.average(second.ndmi[ndmi_valid], weights=weights[ndmi_valid])), 3),
                "moisture_stress_km2": moisture_stress_km2,
                "moisture_image": render(second.ndmi, ndmi_valid, missing=grid.mask & ~ndmi_valid,
                                           stops=_NDMI_STOPS, palette=_NDMI_PALETTE),
            })

    if first.scl is not None and second.scl is not None:
        scl_valid = valid & np.isfinite(first.scl) & np.isfinite(second.scl)
        if scl_valid.any():
            veg_to_bare = scl_valid & (first.scl == 4) & (second.scl == 5)
            output["veg_to_bare_km2"] = round(float(weights[veg_to_bare].sum()) / 100.0, 6)

    driver = _driver_assessment(
        loss_percent, gain_percent, mean_dnbr, burn_affected_km2, loss_km2, moisture_stress_km2, valid_km2
    )
    output["driver_summary"] = driver
    plain_summary, recommendations = _plain_language_report(
        valid_ha, flagged_ha, loss_percent, gain_ha, gain_percent, coverage_pct,
        baseline_ndvi, comparison_ndvi,
        round(burn_affected_km2 * 100, 1) if burn_affected_km2 is not None else None,
        round(moisture_stress_km2 * 100, 1) if moisture_stress_km2 is not None else None,
        driver, patches,
    )
    output["plain_summary"] = plain_summary
    output["recommendations"] = recommendations
    if minimum_patch_ha is not None:
        output.update(screen_forest_change(grid, first, second, drop, valid, baseline_min, minimum_patch_ha,
                                           classes, reference_note, render))
    return output
