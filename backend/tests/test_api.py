from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from forestguard import analysis, api as routes
from forestguard.db import Analysis, Base, User, get_db
from forestguard.main import create_app
from forestguard.providers import FireFeed, parse_fires
from forestguard.raster import Frame, ProviderError
from forestguard.schemas import Scene


class SatelliteFixture:
    source = "Provider test fixture"
    analysis_note = "Test fixture"

    def pair(self, grid, baseline, comparison):
        initial = np.full(grid.mask.shape, .7)
        final = initial.copy()
        final[:, :grid.width // 2] = .35

        def frame(values, date):
            observed = datetime.combine(date, datetime.min.time(), timezone.utc)
            return Frame(values, grid.mask, Scene(id=str(date), acquired_at=observed, cloud_percent=10))

        return frame(initial, baseline), frame(final, comparison)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(analysis, "satellite_provider", SatelliteFixture)
    monkeypatch.setattr(analysis, "load_reference", lambda grid, _: (np.full(grid.mask.shape, 10), None))
    now = datetime.now(timezone.utc)
    acquired = now - timedelta(hours=2)
    rows = ["latitude,longitude,acq_date,acq_time,confidence,frp",
            f"14.63,74.87,{acquired:%Y-%m-%d},{acquired:%H%M},h,11.2"]
    monkeypatch.setattr(routes, "fire_feed", lambda: FireFeed(parse_fires(rows, now), now))
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    app = create_app(initialize=False)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    with TestClient(app) as api:
        yield api, engine
    engine.dispose()


def register(api, address):
    response = api.post("/api/auth/register", json={"email": address, "password": "A passing phrase"})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def sample_request(api):
    area = api.get("/api/areas").json()["items"][0]
    return {"title": "Private vegetation study", "region": area["region"], "geometry": area["geometry"],
            "baseline_date": "2023-08-03", "comparison_date": "2023-08-13"}


def test_auth_analysis_and_export_are_owner_scoped(client):
    api, engine = client
    body = sample_request(api)
    assert api.post("/api/analyses", json=body).status_code == 401
    owner = register(api, "owner@example.com")
    other = register(api, "other@example.com")
    with Session(engine) as db:
        assert db.scalar(select(User).where(User.email == "owner@example.com")).password_hash.startswith("$argon2")
    response = api.post("/api/analyses", json=body, headers=owner)
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["mode"] == "live" and 0 < result["loss_percent"] < 100
    assert result["baseline_ndvi"] > result["comparison_ndvi"]
    assert result["before_image"].startswith("data:image/png;base64,")
    assert result["plain_summary"]["headline"]
    assert result["fire_context"]["fires_inside"] == 1
    assert len(result["recommendations"]) == 3
    path = "/api/analyses/" + result["id"]
    assert api.get(path, headers=owner).status_code == 200
    assert api.get(path, headers=other).status_code == 404
    assert api.get(path + "/export", headers=other).status_code == 404
    assert api.get("/api/analyses?q=Private", headers=owner).json()["total"] == 1
    assert api.get(path + "/export?format=json", headers=owner).json()["threshold"] == .20
    export = api.get(path + "/export?format=csv", headers=owner)
    assert export.status_code == 200 and "attachment" in export.headers["Content-Disposition"]
    assert "loss_percent" in export.text and "Private vegetation study" in export.text
    geojson = api.get(path + "/export?format=geojson", headers=owner)
    assert geojson.status_code == 200 and geojson.json()["type"] == "Feature"
    assert geojson.json()["properties"]["title"] == "Private vegetation study"


def test_patch_reviews_exports_and_history_are_scoped_to_the_owner(client):
    api, _ = client
    owner = register(api, "reviewer@example.com")
    other = register(api, "visitor@example.com")
    body = sample_request(api)
    first = api.post("/api/analyses", json=body, headers=owner).json()
    second = api.post("/api/analyses", json={**body, "comparison_date": "2024-08-13"}, headers=owner).json()
    api.post("/api/analyses", json={**body, "threshold": .25}, headers=owner).raise_for_status()
    api.post("/api/analyses", json={**body, "comparison_date": "2025-08-13"}, headers=other).raise_for_status()
    path = "/api/analyses/" + first["id"]
    history = api.get(path + "/history", headers=owner)
    assert [p["id"] for p in history.json()] == [first["id"], second["id"]]
    assert api.get(path + "/history", headers=other).status_code == 404
    patch = first["review_patches"][0]
    review = {"status": "change_observed", "notes": "Compared a third acquisition."}
    assert api.put(path + "/reviews/999", json=review, headers=owner).status_code == 404
    assert api.put(path + "/reviews/1", json=review, headers=other).status_code == 404
    assert api.put(path + "/reviews/1", json=review, headers=owner).json()["notes"] == review["notes"]
    assert api.put(path + "/reviews/1", json={**review, "status": "dismissed"}, headers=owner).status_code == 200
    assert api.get(path + "/reviews", headers=other).status_code == 404
    assert api.get(path + "/reviews", headers=owner).json()[0]["status"] == "dismissed"
    export = api.get(path + "/export?format=patches", headers=owner).json()
    assert export["type"] == "FeatureCollection"
    feature = export["features"][0]
    assert feature["geometry"] == patch["geometry"]
    assert feature["properties"]["review"]["status"] == "dismissed"
    assert feature["properties"]["kind"] == "possible_tree_cover_loss"


def test_archived_case_is_public_and_keeps_source_acquisitions(client):
    api, _ = client
    path = "/api/analyses/guacamayo-2021-2024"
    result = api.get(path).raise_for_status().json()
    assert result["mode"] == "archive"
    assert result["screening"]["affected_ha"] == pytest.approx(811.4529, abs=.0001)
    assert result["screening"]["patch_count"] == 195
    assert result["baseline_scene"]["id"] == "S2A_19LCF_20210723_0_L2A"
    assert result["comparison_scene"]["id"] == "S2B_19LCF_20240722_0_L2A"
    assert result["before_rgb"].startswith("data:image/png;base64,")
    assert len(api.get(path + "/export?format=patches").json()["features"]) == 25


def test_watchlist_crud_and_fire_insights_clustering(client):
    api, _ = client
    assert api.get("/api/watchlist").status_code == 401
    owner = register(api, "ranger@example.com")
    other = register(api, "viewer@example.com")
    area = api.get("/api/areas").json()["items"][0]
    created = api.post("/api/watchlist", json={
        "name": "Sirsi Buffer Zone", "region": area["region"], "category": "Protected Reserve",
        "notes": "Priority dry-season patrol sector", "geometry": area["geometry"],
    }, headers=owner)
    assert created.status_code == 201, created.text
    watch_id = created.json()["id"]
    assert api.get("/api/watchlist", headers=owner).json()["total"] == 1
    assert api.delete(f"/api/watchlist/{watch_id}", headers=other).status_code == 404

    insights = api.get("/api/fires/insights", headers=owner)
    assert insights.status_code == 200, insights.text
    payload = insights.json()
    assert payload["total_fires"] == 1
    assert len(payload["clusters"]) == 1
    assert payload["clusters"][0]["max_frp_mw"] == 11.2
    assert any(r["is_custom"] and r["name"] == "Sirsi Buffer Zone" and r["risk_level"] == "critical"
               for r in payload["reserve_risks"])

    assert api.delete(f"/api/watchlist/{watch_id}", headers=owner).status_code == 204
    assert api.get("/api/watchlist", headers=owner).json()["total"] == 0
    assert len(api.get("/api/case-studies").json()) >= 3


def test_invalid_geometry_and_date_are_rejected(client):
    api, _ = client
    headers = register(api, "student@example.com")
    body = sample_request(api)
    crossed = {"type": "Polygon", "coordinates": [[[75, 14], [76, 15], [76, 14], [75, 15], [75, 14]]]}
    for invalid in ({**body, "comparison_date": body["baseline_date"]}, {**body, "geometry": crossed}):
        response = api.post("/api/analyses", json=invalid, headers=headers)
        assert response.status_code == 422
        assert response.json()["error"]["fields"]


def test_outages_never_create_a_result_or_show_zero_as_a_fire_count(client, monkeypatch):
    api, _ = client

    def unavailable(*_args):
        raise ProviderError("Upstream unavailable.")

    monkeypatch.setattr(SatelliteFixture, "pair", unavailable)
    monkeypatch.setattr(routes, "fire_feed", lambda: FireFeed([], None, "unavailable", "Upstream unavailable."))
    headers = register(api, "student@example.com")
    response = api.post("/api/analyses", json=sample_request(api), headers=headers)
    assert response.status_code == 503 and response.json()["error"]["code"] == "provider_unavailable"
    assert api.get("/api/analyses", headers=headers).json()["total"] == 0
    summary = api.get("/api/dashboard/summary").json()
    assert summary["active_fires"] is None and summary["fire_status"] == "unavailable"
    fires = api.get("/api/fires").json()
    assert fires["items"] == [] and fires["data_at"] is None


def test_previous_synthetic_records_are_excluded_from_all_public_outputs(client):
    api, engine = client
    with Session(engine) as db:
        db.add(Analysis(id="old-record", title="Historic training record", region="Uttara Kannada",
                        payload={"mode": "demo", "loss_km2": 99}))
        db.commit()
    assert api.get("/api/analyses").json()["total"] == 0
    assert api.get("/api/analyses/old-record").status_code == 404
    assert api.get("/api/analyses/old-record/export").status_code == 404
    summary = api.get("/api/dashboard/summary").json()
    assert summary["recent_analyses"] == 0 and summary["potential_loss_km2"] == 0
    assert summary["active_fires"] == 1
    assert api.get("/api/alerts?type=forest_loss").json()["total"] == 0
    assert api.get("/api/fires?severity=high").json()["items"][0]["frp_mw"] == 11.2
    case = api.get("/api/case-studies/lahaina-2023").json()
    assert case["baseline_date"] == "2023-08-03" and case["comparison_date"] == "2023-08-13"

