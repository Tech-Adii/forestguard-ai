import csv
import json
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, Response
from shapely.geometry import shape
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from .analysis import analyze
from .archive import guacamayo_report
from .auth import CurrentUser, Db, OptionalUser
from .db import Analysis, Review, WatchlistArea, utcnow
from .geometry import area_polygon
from .providers import build_fire_insights, fire_feed, statuses
from .raster import CoverageError, ProviderError
from .schemas import (
    Alert, AnalysisCard, AnalysisRequest, AnalysisResult, Area, CaseStudy,
    FireInsights, FollowUp, Health, Page, PatchReview, PolygonInput, ProviderStatus, ReviewInput, Summary,
    WatchlistCreate, WatchlistItem,
)
from .study_areas import AREAS, CASE_STUDIES, GUACAMAYO, MAUI

router = APIRouter()
PageNumber = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]
AlertType = Literal["fire", "forest_loss"]
Severity = Literal["low", "medium", "high"]


def analysis_model(row, model=AnalysisResult):
    return model.model_validate({
        **row.payload, "id": row.id, "created_at": row.created_at.replace(tzinfo=timezone.utc)
    })


def check_range(date_from, date_to):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "The start date must be on or before the end date.")


def query_analyses(user, region=None, date_from=None, date_to=None, q=None):
    check_range(date_from, date_to)
    statement = select(Analysis)
    visible = Analysis.owner_id.is_(None)
    if user:
        visible = or_(visible, Analysis.owner_id == user.id)
    statement = statement.where(visible, Analysis.payload["mode"].as_string() == "live")
    if region:
        statement = statement.where(Analysis.region == region)
    if date_from:
        statement = statement.where(Analysis.created_at >= datetime.combine(date_from, time.min))
    if date_to:
        statement = statement.where(Analysis.created_at <= datetime.combine(date_to, time.max))
    if q:
        statement = statement.where(or_(Analysis.title.icontains(q, autoescape=True), Analysis.region.icontains(q, autoescape=True)))
    return statement.order_by(Analysis.created_at.desc(), Analysis.id)


def find_analysis(db, user, analysis_id):
    row = db.get(Analysis, analysis_id)
    if row is None or row.payload.get("mode") != "live" or (row.owner_id is not None and (user is None or row.owner_id != user.id)):
        raise HTTPException(404, "Analysis not found.")
    return row


def matches(alert, region, date_from, date_to, severity=None):
    day = alert.timestamp.date()
    return ((not region or alert.region == region) and (not date_from or day >= date_from)
            and (not date_to or day <= date_to) and (not severity or alert.severity == severity))


def loss_alert(row):
    data = row.payload
    screening = data.get("screening") or {}
    patches = data.get("review_patches") or []
    patch = patches[0] if patches else None
    center = shape(data["geometry"]).representative_point() if not patch else None
    percent = data["loss_percent"]
    area = screening.get("affected_ha", data["loss_km2"] * 100)
    kind = "Possible tree-cover loss" if screening.get("kind") == "possible_tree_cover_loss" else "Vegetation decrease"
    severity_percent = (screening.get("affected_percent") or 0) if screening else percent
    position_note = "The marker shows the largest patch." if patch else "The marker represents the study area."
    return Alert(id=f"loss-{row.id}", title=f"{kind} · {row.title}", region=row.region, type="forest_loss",
                 severity="high" if severity_percent >= 20 else "medium" if severity_percent >= 8 else "low",
                 confidence=data["confidence"], timestamp=row.created_at.replace(tzinfo=timezone.utc),
                 longitude=patch["longitude"] if patch else center.x, latitude=patch["latitude"] if patch else center.y,
                 mode=data["mode"], source=data["source"], analysis_id=row.id,
                 description=f"{area:.2f} ha met the screening criteria. {position_note}")


def paginate(items, page, page_size, **metadata):
    offset = (page - 1) * page_size
    return {"items": items[offset:offset + page_size], "total": len(items), "page": page, "page_size": page_size, **metadata}


@router.get("/health", response_model=Health, tags=["System"])
def health():
    return Health()


@router.get("/providers/status", response_model=ProviderStatus, tags=["System"])
def provider_status():
    return statuses()


@router.get("/areas", response_model=Page[Area], tags=["Monitoring"])
def areas(region: str | None = None, page: PageNumber = 1, page_size: PageSize = 25):
    return paginate([area for area in AREAS if not region or area.region == region], page, page_size)


@router.get("/case-studies", response_model=list[CaseStudy], tags=["Analyses"])
def case_studies():
    return CASE_STUDIES


@router.get("/case-studies/lahaina-2023", response_model=CaseStudy, tags=["Analyses"])
def lahaina_case():
    return CaseStudy(area=MAUI, baseline_date=date(2023, 8, 3), comparison_date=date(2023, 8, 13),
                     reference_url="https://nasaacres.github.io/maui-wildfires")


def watchlist_model(row: WatchlistArea) -> WatchlistItem:
    polygon = PolygonInput.model_validate(row.geometry)
    return WatchlistItem(
        id=row.id, name=row.name, region=row.region, category=row.category, notes=row.notes,
        created_at=row.created_at.replace(tzinfo=timezone.utc), geometry=polygon,
        area_km2=round(area_polygon(shape(polygon.model_dump())), 4),
    )


@router.get("/watchlist", response_model=Page[WatchlistItem], tags=["Monitoring"])
def list_watchlist(db: Db, user: CurrentUser, page: PageNumber = 1, page_size: PageSize = 50):
    rows = list(db.scalars(select(WatchlistArea).where(WatchlistArea.owner_id == user.id)
                           .order_by(WatchlistArea.created_at.desc(), WatchlistArea.id)))
    return paginate([watchlist_model(row) for row in rows], page, page_size)


@router.post("/watchlist", response_model=WatchlistItem, status_code=201, tags=["Monitoring"])
def create_watchlist(body: WatchlistCreate, db: Db, user: CurrentUser):
    row = WatchlistArea(id=str(uuid4()), owner_id=user.id, name=body.name, region=body.region,
                        category=body.category, notes=body.notes, geometry=body.geometry.model_dump(mode="json"))
    db.add(row)
    db.commit()
    return watchlist_model(row)


@router.delete("/watchlist/{area_id}", status_code=204, tags=["Monitoring"])
def delete_watchlist(area_id: str, db: Db, user: CurrentUser):
    row = db.get(WatchlistArea, area_id)
    if row is None or row.owner_id != user.id:
        raise HTTPException(404, "Watchlist area not found.")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.post("/analyses", response_model=AnalysisResult, status_code=201, tags=["Analyses"])
def create_analysis(body: AnalysisRequest, db: Db, user: CurrentUser):
    try:
        payload = analyze(body, fire_provider=fire_feed)
    except CoverageError as exc:
        raise HTTPException(422, str(exc)) from None
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from None
    row = Analysis(id=str(uuid4()), owner_id=user.id, title=body.title, region=body.region, payload=payload)
    db.add(row)
    db.commit()
    return analysis_model(row)


@router.get("/analyses", response_model=Page[AnalysisCard], tags=["Analyses"])
def analyses(db: Db, user: OptionalUser, region: str | None = None, date_from: date | None = None,
             date_to: date | None = None, q: Annotated[str | None, Query(max_length=120)] = None,
             page: PageNumber = 1, page_size: PageSize = 12):
    statement = query_analyses(user, region, date_from, date_to, q)
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    rows = db.scalars(statement.offset((page - 1) * page_size).limit(page_size))
    return {"items": [analysis_model(row, AnalysisCard) for row in rows], "total": total,
            "page": page, "page_size": page_size}


@router.get("/analyses/{analysis_id}", response_model=AnalysisResult, tags=["Analyses"])
def analysis_detail(analysis_id: str, db: Db, user: OptionalUser):
    if analysis_id == GUACAMAYO.archived_report_id:
        return guacamayo_report()
    return analysis_model(find_analysis(db, user, analysis_id))


def review_model(row):
    return PatchReview(patch_id=row.patch_id, status=row.status, notes=row.notes,
                       updated_at=row.updated_at.replace(tzinfo=timezone.utc))


def owner_analysis(db, user, analysis_id):
    row = find_analysis(db, user, analysis_id)
    if row.owner_id != user.id:
        raise HTTPException(404, "Analysis not found.")
    return row


@router.get("/analyses/{analysis_id}/history", response_model=list[FollowUp], tags=["Analyses"])
def analysis_history(analysis_id: str, db: Db, user: OptionalUser):
    initial = find_analysis(db, user, analysis_id)
    current = initial.payload
    screening = current.get("screening")
    if not screening:
        return []
    payload = Analysis.payload
    statement = select(
        Analysis.id, payload["geometry"].label("geometry"), payload["screening"].label("screening"),
        payload["comparison_scene"].label("comparison"),
    ).where(
        Analysis.owner_id == initial.owner_id,
        payload["mode"].as_string() == "live",
        payload["source"].as_string() == current["source"],
        payload["baseline_scene"]["id"].as_string() == current["baseline_scene"]["id"],
        payload["threshold"].as_float() == current["threshold"],
        payload["baseline_min_ndvi"].as_float() == current["baseline_min_ndvi"],
        payload["screening"]["method_version"].as_string() == screening["method_version"],
        payload["screening"]["kind"].as_string() == screening["kind"],
        payload["screening"]["minimum_patch_ha"].as_float() == screening["minimum_patch_ha"],
    ).order_by((Analysis.id == analysis_id).desc(), Analysis.created_at.desc())
    dates = {}
    for row in db.execute(statement):
        acquired_at = row.comparison["acquired_at"]
        if row.geometry == current["geometry"] and acquired_at not in dates:
            dates[acquired_at] = FollowUp(
                id=row.id, acquired_at=acquired_at, affected_ha=row.screening["affected_ha"],
                observed_ha=row.screening["observed_ha"], observed_tree_ha=row.screening.get("observed_tree_ha"),
            )
    return sorted(dates.values(), key=lambda point: point.acquired_at)


@router.get("/analyses/{analysis_id}/reviews", response_model=list[PatchReview], tags=["Analyses"])
def list_reviews(analysis_id: str, db: Db, user: CurrentUser):
    owner_analysis(db, user, analysis_id)
    rows = db.scalars(select(Review).where(Review.analysis_id == analysis_id).order_by(Review.patch_id))
    return [review_model(row) for row in rows]


@router.put("/analyses/{analysis_id}/reviews/{patch_id}", response_model=PatchReview, tags=["Analyses"])
def save_review(analysis_id: str, patch_id: int, body: ReviewInput, db: Db, user: CurrentUser):
    analysis = owner_analysis(db, user, analysis_id)
    if not any(patch["id"] == patch_id for patch in analysis.payload.get("review_patches", [])):
        raise HTTPException(404, "Review patch not found.")
    keys = (analysis_id, patch_id)
    review = db.get(Review, keys)
    if review is None:
        review = Review(analysis_id=analysis_id, patch_id=patch_id, **body.model_dump())
        db.add(review)
    review.status, review.notes, review.updated_at = body.status, body.notes, utcnow()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        review = db.get(Review, keys)
        if review is None:
            raise
        review.status, review.notes, review.updated_at = body.status, body.notes, utcnow()
        db.commit()
    return review_model(review)


def csv_text(value):
    if isinstance(value, str) and (value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@"))):
        return "'" + value
    return value


@router.get("/analyses/{analysis_id}/export", response_class=Response, tags=["Analyses"],
            responses={200: {"content": {"application/json": {}, "text/csv": {}, "application/geo+json": {}}}})
def export(analysis_id: str, db: Db, user: OptionalUser, format: Literal["json", "csv", "geojson", "patches"] = "json"):
    result = analysis_detail(analysis_id, db, user)
    suffix = "patches.geojson" if format == "patches" else format
    headers = {"Content-Disposition": f'attachment; filename="forestguard-{result.id}.{suffix}"'}
    values = result.model_dump(mode="json", exclude={"before_image", "after_image", "change_image", "before_rgb", "after_rgb",
                                                     "recovery_image", "burn_image", "moisture_image", "screening_image"})
    if format == "json":
        return JSONResponse(values, headers=headers)
    if format == "geojson":
        geometry = values.pop("geometry")
        values.pop("review_patches")
        return JSONResponse({"type": "Feature", "id": result.id, "geometry": geometry, "properties": values},
                            media_type="application/geo+json", headers=headers)
    if format == "patches":
        if result.screening is None:
            raise HTTPException(422, "Run a new comparison to export mapped patches.")
        row = db.get(Analysis, result.id) if user and result.mode == "live" else None
        reviews = {}
        if row and row.owner_id == user.id:
            reviews = {review.patch_id: review.model_dump(mode="json") for review in list_reviews(result.id, db, user)}
        features = []
        for patch in values["review_patches"]:
            geometry = patch.pop("geometry")
            features.append({"type": "Feature", "id": patch["id"], "geometry": geometry, "properties": {
                **patch, "kind": result.screening.kind, "review": reviews.get(patch["id"]),
            }})
        return JSONResponse({"type": "FeatureCollection", "features": features,
                             "total_screened_patches": result.screening.patch_count},
                            media_type="application/geo+json", headers=headers)
    values.pop("geometry")
    values.pop("bounds")
    values.pop("review_patches")
    values.update({f"screening_{field}": value for field, value in (values.pop("screening") or {}).items()})
    for key in ("baseline_scene", "comparison_scene"):
        scene = values.pop(key)
        values.update({f"{key}_{field}": value for field, value in scene.items()})
    driver = values.pop("driver_summary", None) or {}
    values["driver_category"] = driver.get("category")
    values["driver_label"] = driver.get("label")
    plain = values.pop("plain_summary", None) or {}
    values["plain_headline"] = plain.get("headline")
    health = values.pop("health_score", None) or {}
    values["health_score"] = health.get("score")
    values["health_grade"] = health.get("grade")
    if values.get("recommendations"):
        values["recommendations"] = " | ".join(values["recommendations"])
    for nested in ("burn_severity", "canopy_classes", "severity_breakdown", "patch_stats", "fire_context"):
        if values.get(nested) is not None:
            values[nested] = json.dumps(values[nested], sort_keys=True)
    values["limitations"] = " | ".join(values["limitations"])
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=list(values))
    writer.writeheader()
    writer.writerow({key: csv_text(value) for key, value in values.items()})
    return Response(output.getvalue(), media_type="text/csv", headers=headers)


@router.get("/fires", response_model=Page[Alert], tags=["Monitoring"])
def fires(region: str | None = None, date_from: date | None = None, date_to: date | None = None,
          severity: Severity | None = None, page: PageNumber = 1, page_size: PageSize = 25):
    check_range(date_from, date_to)
    feed = fire_feed()
    items = [item for item in feed.items if matches(item, region, date_from, date_to, severity)]
    return paginate(items, page, page_size, mode="live" if feed.fetched_at else None,
                    note=feed.note, data_at=feed.fetched_at, feed_status=feed.status)


@router.get("/fires/insights", response_model=FireInsights, tags=["Monitoring"])
def fire_insights(db: Db, user: OptionalUser):
    feed = fire_feed()
    monitored: list[tuple[Area, bool]] = [(area, False) for area in AREAS]
    if user:
        rows = db.scalars(select(WatchlistArea).where(WatchlistArea.owner_id == user.id))
        for row in rows:
            monitored.append((Area(id=row.id, name=row.name, region=row.region,
                                   geometry=PolygonInput.model_validate(row.geometry), description=row.notes or row.category), True))
    return build_fire_insights(feed, monitored)


@router.get("/alerts", response_model=Page[Alert], tags=["Monitoring"])
def alerts(db: Db, user: OptionalUser, region: str | None = None, date_from: date | None = None,
           date_to: date | None = None, severity: Severity | None = None, type: AlertType | None = None,
           page: PageNumber = 1, page_size: PageSize = 20):
    check_range(date_from, date_to)
    feed = fire_feed() if type != "forest_loss" else None
    items = list(feed.items) if feed else []
    if type != "fire":
        rows = db.scalars(query_analyses(user, region, date_from, date_to))
        items.extend(loss_alert(row) for row in rows
                     if (row.payload.get("screening") or {}).get("affected_ha", row.payload["loss_km2"] * 100) > 0)
    items = sorted((item for item in items if matches(item, region, date_from, date_to, severity)),
                   key=lambda item: item.timestamp, reverse=True)
    return paginate(items, page, page_size, mode="live" if items or (feed and feed.fetched_at) else None,
                    note=feed.note if feed else None, data_at=feed.fetched_at if feed else None,
                    feed_status=feed.status if feed else None)


@router.get("/dashboard/summary", response_model=Summary, tags=["Monitoring"])
def dashboard(db: Db, user: OptionalUser, region: str | None = None, date_from: date | None = None,
              date_to: date | None = None, type: AlertType | None = None):
    check_range(date_from, date_to)
    rows = list(db.scalars(query_analyses(user, region, date_from, date_to))) if type != "fire" else []
    feed = fire_feed() if type != "forest_loss" else None
    fire_count = sum(matches(item, region, date_from, date_to) for item in feed.items) if feed and feed.fetched_at else None
    cards = [analysis_model(row, AnalysisCard) for row in rows[:6]]
    trend = [{"date": card.created_at.date().isoformat(), "title": card.title, "hectares": round(card.loss_km2 * 100, 2),
              "mode": card.mode} for card in reversed(cards)]
    custom_areas = 0
    if user:
        watch_rows = db.scalars(select(WatchlistArea).where(WatchlistArea.owner_id == user.id))
        custom_areas = sum(not region or row.region == region for row in watch_rows)
    return {
        "monitored_areas": sum(not region or area.region == region for area in AREAS) + custom_areas,
        "recent_analyses": len(rows),
        "potential_loss_km2": round(sum(row.payload["loss_km2"] for row in rows), 6),
        "total_gain_km2": round(sum(row.payload.get("gain_km2", 0.0) for row in rows), 6),
        "active_fires": fire_count, "data_at": feed.fetched_at if feed else None,
        "fire_status": feed.status if feed else None, "fire_note": feed.note if feed else None,
        "recent": cards, "trend": trend,
    }
