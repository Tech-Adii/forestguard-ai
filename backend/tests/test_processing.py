from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
import pytest
from shapely.geometry import Polygon, shape

from forestguard.geometry import Grid, area_polygon, make_grid
from forestguard.raster import Frame, ProviderError, compute, vegetation_index


def frame(ndvi, clear):
    index = np.array(ndvi)
    scene = SimpleNamespace(id="test", acquired_at=datetime.now(timezone.utc))
    return Frame(vegetation_index((1 - index) / 4, (1 + index) / 4), np.array(clear), scene)


def test_ndvi_threshold_uses_valid_overlap_and_pixel_area():
    grid = SimpleNamespace(hectares=np.array([[1., 2.], [3., 4.]]), mask=np.full((2, 2), True))
    before = frame([[.8, .7], [.4, .9]], [[True, True], [True, True]])
    after = frame([[.3, .65], [.1, .2]], [[True, True], [True, False]])
    result = compute(grid, before, after)
    assert result["loss_km2"] == pytest.approx(.01)
    assert result["loss_percent"] == pytest.approx(16.67)
    assert result["coverage_percent"] == 60
    assert result["baseline_ndvi"] > result["comparison_ndvi"]


def test_no_overlap_has_readable_error():
    grid = SimpleNamespace(hectares=np.ones((1, 2)), mask=np.full((1, 2), True))
    with pytest.raises(ProviderError, match="no overlapping"):
        compute(grid, frame([[.8, .8]], [[False, True]]), frame([[.2, .2]], [[True, False]]))


def test_grid_centers_respect_polygon_holes():
    outline = [(75, 14), (75.03, 14), (75.03, 14.03), (75, 14.03)]
    hole = [(75.01, 14.01), (75.02, 14.01), (75.02, 14.02), (75.01, 14.02)]
    polygon = Polygon(outline, [hole])
    grid = make_grid(polygon, target_m=2000, max_pixels=3)
    expected = np.ones((3, 3), dtype=bool)
    expected[1, 1] = False
    np.testing.assert_array_equal(grid.mask, expected)
    assert grid.hectares[grid.mask].sum() / 100 == pytest.approx(area_polygon(polygon))


def test_multispectral_dnbr_ndmi_recovery_and_scl_classification():
    grid = SimpleNamespace(hectares=np.full((2, 2), 2.0), mask=np.full((2, 2), True))
    before = Frame(
        ndvi=np.array([[.75, .72], [.22, .68]]),
        valid=np.full((2, 2), True),
        scene=SimpleNamespace(id="before", acquired_at=datetime.now(timezone.utc)),
        nbr=np.array([[.65, .60], [.10, .55]]),
        ndmi=np.array([[.35, .30], [-.05, .28]]),
        scl=np.array([[4, 4], [5, 4]]),
    )
    after = Frame(
        ndvi=np.array([[.20, .35], [.55, .66]]),
        valid=np.full((2, 2), True),
        scene=SimpleNamespace(id="after", acquired_at=datetime.now(timezone.utc)),
        nbr=np.array([[-.10, .05], [.25, .53]]),
        ndmi=np.array([[-.15, -.05], [.20, .25]]),
        scl=np.array([[5, 5], [4, 4]]),
    )
    result = compute(grid, before, after)
    assert result["loss_km2"] == pytest.approx(.04)
    assert result["gain_km2"] == pytest.approx(.02)
    assert result["burn_affected_km2"] == pytest.approx(.04)
    assert result["moisture_stress_km2"] == pytest.approx(.04)
    assert result["veg_to_bare_km2"] == pytest.approx(.04)
    assert result["burn_severity"]["high_ha"] == pytest.approx(2.0)
    assert result["burn_severity"]["moderate_high_ha"] == pytest.approx(2.0)
    assert result["driver_summary"]["category"] == "burn_scar"
    assert result["burn_image"].startswith("data:image/png;base64,")
    assert result["moisture_image"].startswith("data:image/png;base64,")
    assert result["recovery_image"].startswith("data:image/png;base64,")
    assert result["carbon_tco2e_min"] == pytest.approx(600.0)
    assert result["patch_stats"]["patch_count"] == 1
    assert result["patch_stats"]["largest_patch_ha"] == pytest.approx(4.0)
    assert result["severity_breakdown"]["severe_ha"] == pytest.approx(2.0)
    assert result["severity_breakdown"]["moderate_ha"] == pytest.approx(2.0)
    assert 0 <= result["health_score"]["score"] <= 100
    assert "burn" in result["plain_summary"]["story"].lower()
    assert len(result["recommendations"]) == 3


def test_forest_screening_uses_tree_class_baseline_crossing_and_minimum_patch():
    grid = Grid((0, 0, 4, 3), 4, 3, 10, np.full((3, 4), 0.3), np.ones((3, 4), dtype=bool))
    first = frame([[.8, .8, .8, .8], [.8, .8, .4, .85], [.8, .8, .8, .8]], grid.mask)
    second = frame([[.3, .3, .3, .3], [.8, .52, .1, .6], [.3, .8, .8, .8]],
                   [[True, True, False, True], [True, True, True, True], [True, True, True, True]])
    classes = np.array([[10, 10, 10, 40], [10, 10, 10, 10], [10, 10, 0, 10]])
    result = compute(grid, first, second, classes=classes, minimum_patch_ha=.5)
    screen = result["screening"]
    assert screen["kind"] == "possible_tree_cover_loss"
    assert screen["reference_coverage_percent"] == 91.67
    assert screen["tree_overlap_percent"] == 90
    assert screen["baseline_canopy_ha"] == 2.4
    assert screen["comparison_canopy_ha"] == 1.5
    assert screen["candidate_ha"] == .9
    assert screen["affected_ha"] == .6
    assert screen["affected_percent"] == 25
    assert screen["patch_count"] == 1
    feature = result["review_patches"][0]
    assert feature["mean_ndvi_drop"] == .5
    assert shape(feature["geometry"]).bounds == (0, 2, 2, 3)
    fallback = compute(grid, first, second, minimum_patch_ha=.5, reference_note="Test unavailable")
    assert fallback["screening"]["kind"] == "vegetation_decrease"
    assert fallback["screening"]["reference_tree_ha"] is None
    assert fallback["screening"]["reference_note"] == "Test unavailable"
