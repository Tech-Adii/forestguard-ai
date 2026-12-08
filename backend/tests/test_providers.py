from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace

import httpx
import numpy as np
import pytest
from PIL import Image

from forestguard import providers
from forestguard.earth_search import asset_url, select_scenes
from forestguard.providers import CDSERaster, FireFeed, fire_feed, parse_fires
from forestguard.raster import ProviderError
from forestguard.schemas import Scene


def test_nasa_parser_filters_by_region_utc_window_and_duplicates():
    now = datetime(2026, 11, 15, 12, tzinfo=timezone.utc)
    lines = [
        "latitude,longitude,acq_date,acq_time,confidence,frp",
        "14.63,74.87,2026-11-15,0830,h,11.2",
        "14.63,74.87,2026-11-15,0830,h,11.2",
        "14.63,74.87,2026-11-14,0830,n,1.3",
        "38.41,30.97,2026-11-15,0830,n,1.3",
    ]
    result = parse_fires(lines, now)
    assert len(result) == 1
    assert result[0].frp_mw == 11.2
    assert result[0].severity == "high"
    assert result[0].timestamp.hour == 8
    with pytest.raises(ProviderError):
        parse_fires(["Invalid MAP_KEY"], now)


def test_firms_outage_returns_only_a_recent_real_cached_feed(monkeypatch):
    now = datetime(2026, 11, 15, 12, tzinfo=timezone.utc)
    monkeypatch.setattr(providers, "_fire_cache", None)
    monkeypatch.setattr(providers, "_last_fire_success", None)
    monkeypatch.setattr(providers, "monotonic", lambda: 8000)
    monkeypatch.setattr(providers, "fetch_fires", lambda: FireFeed([], now))
    assert fire_feed().status == "current"

    def unavailable():
        raise ProviderError("Network unavailable")

    monkeypatch.setattr(providers, "fetch_fires", unavailable)
    monkeypatch.setattr(providers, "monotonic", lambda: 8400)
    assert fire_feed().status == "stale"
    assert fire_feed().fetched_at == now
    monkeypatch.setattr(providers, "monotonic", lambda: 12000)
    assert fire_feed().status == "unavailable"
    assert fire_feed().fetched_at is None


def test_cdse_float_tiff_reads_mask_without_rasterio():
    content = BytesIO()
    expected = np.array([[.65, -9999], [.38, .02]], dtype=np.float32)
    Image.fromarray(expected).save(content, format="TIFF")
    scene = Scene(id="fixture", acquired_at=datetime(2023, 8, 3, tzinfo=timezone.utc))

    def response(request):
        assert request.url.path == "/process/v1"
        return httpx.Response(200, content=content.getvalue())

    with httpx.Client(transport=httpx.MockTransport(response)) as client:
        frame = CDSERaster()._frame(client, SimpleNamespace(width=2, height=2, bounds=(0, 0, 1, 1)), scene)
    np.testing.assert_array_equal(frame.ndvi, expected)
    np.testing.assert_array_equal(frame.valid, [[True, False], [True, True]])


def test_catalog_filters_partial_and_cloudy_tiles_and_rejects_foreign_hosts():
    shape = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]}
    file = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/test/B04.tif"
    item = {"id": "covers-study", "geometry": shape,
            "properties": {"datetime": "2023-08-03T00:00:00Z", "eo:cloud_cover": 10},
            "assets": {band: {"href": file} for band in ("red", "nir", "scl")}}
    cloudy = {**item, "id": "cloudy", "properties": {**item["properties"], "eo:cloud_cover": 70}}
    grid = SimpleNamespace(bounds=(.1, .1, .9, .9))
    assert select_scenes([cloudy, item], grid, date(2023, 8, 3)) == [item]
    assert asset_url(item["assets"]["red"]) == file
    with pytest.raises(ProviderError):
        asset_url({"href": "https://example.com/rasters/B04.tif"})

