from datetime import date, datetime, timezone
from math import isfinite
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from .config import MAX_AREA_KM2, MAX_SPAN_DEGREES

Mode = Literal["live", "archive"]
FeedStatus = Literal["current", "stale", "unavailable"]
Point = tuple[float, float]
Bounds = tuple[float, float, float, float]


class PolygonInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[Point]] = Field(min_length=1, max_length=12)

    @field_validator("coordinates")
    @classmethod
    def valid_rings(cls, rings: list[list[Point]]):
        for ring in rings:
            if not 4 <= len(ring) <= 500 or ring[0] != ring[-1]:
                raise ValueError("Each ring needs 4–500 positions, and its first and last positions must match.")
            if any(not isfinite(x) or not isfinite(y) or not -180 <= x <= 180 or not -80 <= y <= 84 for x, y in ring):
                raise ValueError("Use [longitude, latitude] within ±180° longitude and 80°S–84°N latitude.")
        return rings


def validate_polygon_area(polygon_input: PolygonInput) -> None:
    """Validate geometric integrity, axis span, and ground area bounds for a polygon input."""
    from .geometry import area_polygon
    from shapely.geometry import shape

    polygon = shape(polygon_input.model_dump())
    if not polygon.is_valid or polygon.is_empty or polygon.area <= 0:
        raise ValueError("Draw a non-empty polygon with no crossed edges or invalid holes.")
    west, south, east, north = polygon.bounds
    if east - west > MAX_SPAN_DEGREES or north - south > MAX_SPAN_DEGREES:
        raise ValueError(f"The area cannot cross the date line or span more than {MAX_SPAN_DEGREES}° on either axis.")
    area = area_polygon(polygon)
    if not 0.0004 <= area <= MAX_AREA_KM2:
        raise ValueError(f"Choose an area between 400 m² and {MAX_AREA_KM2:,} km².")


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=2, max_length=120)
    region: str = Field(default="Custom area", min_length=2, max_length=100)
    geometry: PolygonInput
    baseline_date: date
    comparison_date: date
    threshold: float = Field(default=0.20, ge=0.05, le=0.60)
    baseline_min_ndvi: float = Field(default=0.50, ge=0.10, le=0.85)
    minimum_patch_ha: float = Field(default=0.5, ge=0, le=100)

    @model_validator(mode="after")
    def check_dates_and_area(self):
        today = datetime.now(timezone.utc).date()
        if not date(2017, 3, 28) <= self.baseline_date < self.comparison_date <= today:
            raise ValueError("Choose a baseline before the comparison date, from March 28, 2017 through today.")
        validate_polygon_area(self.geometry)
        return self


class WatchlistCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=120)
    region: str = Field(default="Custom area", min_length=2, max_length=100)
    category: str = Field(default="Protected Reserve", min_length=2, max_length=60)
    notes: str = Field(default="", max_length=400)
    geometry: PolygonInput

    @model_validator(mode="after")
    def check_area(self):
        validate_polygon_area(self.geometry)
        return self


class WatchlistItem(BaseModel):
    id: str
    name: str
    region: str
    category: str
    notes: str
    created_at: datetime
    geometry: PolygonInput
    area_km2: float


class Area(BaseModel):
    id: str
    name: str
    region: str
    geometry: PolygonInput
    description: str


class CaseStudy(BaseModel):
    area: Area
    baseline_date: date
    comparison_date: date
    reference_url: str
    archived_report_id: str | None = None


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr


class SessionResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: Profile


class Scene(BaseModel):
    id: str
    acquired_at: datetime
    cloud_percent: float | None = None


class Screening(BaseModel):
    kind: Literal["possible_tree_cover_loss", "vegetation_decrease"]
    method_version: str
    reference_note: str | None = None
    reference_coverage_percent: float | None = None
    grid_area_ha: float
    observed_ha: float
    reference_tree_ha: float | None = None
    observed_tree_ha: float | None = None
    tree_overlap_percent: float | None = None
    baseline_canopy_ha: float | None = None
    comparison_canopy_ha: float | None = None
    candidate_ha: float
    affected_ha: float
    affected_percent: float | None = None
    minimum_patch_ha: float
    patch_count: int


class ReviewPatch(BaseModel):
    id: int
    area_ha: float
    longitude: float
    latitude: float
    mean_ndvi_drop: float
    geometry: dict


class ReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Literal["needs_verification", "change_observed", "dismissed"]
    notes: str = Field(default="", max_length=500)


class PatchReview(ReviewInput):
    patch_id: int
    updated_at: datetime


class FollowUp(BaseModel):
    id: str
    acquired_at: datetime
    affected_ha: float
    observed_ha: float
    observed_tree_ha: float | None


class AnalysisCard(BaseModel):
    id: str
    title: str
    region: str
    created_at: datetime
    baseline_date: date
    comparison_date: date
    geometry: PolygonInput
    mode: Mode
    source: str
    area_km2: float
    loss_km2: float
    loss_percent: float
    gain_km2: float = 0.0
    gain_percent: float = 0.0
    driver_summary: dict[str, str] | None = None
    screening: Screening | None = None


class AnalysisResult(AnalysisCard):
    note: str | None
    method: str
    threshold: float
    baseline_min_ndvi: float
    baseline_ndvi: float
    comparison_ndvi: float
    coverage_percent: float
    resolution_m: float
    confidence: str
    limitations: list[str]
    baseline_scene: Scene
    comparison_scene: Scene
    bounds: Bounds
    before_image: str
    after_image: str
    change_image: str
    before_rgb: str | None = None
    after_rgb: str | None = None
    net_change_km2: float = 0.0
    recovery_image: str | None = None
    baseline_nbr: float | None = None
    comparison_nbr: float | None = None
    mean_dnbr: float | None = None
    burn_affected_km2: float | None = None
    burn_severity: dict[str, float] | None = None
    burn_image: str | None = None
    baseline_ndmi: float | None = None
    comparison_ndmi: float | None = None
    moisture_stress_km2: float | None = None
    moisture_image: str | None = None
    veg_to_bare_km2: float | None = None
    canopy_classes: dict[str, dict[str, float]] | None = None
    carbon_tco2e_min: float | None = None
    carbon_tco2e_max: float | None = None
    severity_breakdown: dict[str, float] | None = None
    patch_stats: dict | None = None
    health_score: dict | None = None
    plain_summary: dict | None = None
    recommendations: list[str] | None = None
    fire_context: dict | None = None
    screening_image: str | None = None
    review_patches: list[ReviewPatch] = Field(default_factory=list)
    case_reference_url: str | None = None


class Alert(BaseModel):
    id: str
    title: str
    region: str
    type: Literal["fire", "forest_loss"]
    severity: Literal["low", "medium", "high"]
    confidence: str | None = None
    timestamp: datetime
    longitude: float
    latitude: float
    source: str
    mode: Mode
    description: str
    analysis_id: str | None = None
    frp_mw: float | None = None


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    mode: Mode | None = None
    note: str | None = None
    data_at: datetime | None = None
    feed_status: FeedStatus | None = None


class ProviderState(BaseModel):
    source: str
    configured: bool
    note: str


class ProviderStatus(BaseModel):
    satellite: ProviderState
    fires: ProviderState


class TrendPoint(BaseModel):
    date: date
    title: str
    hectares: float
    mode: Mode


class Summary(BaseModel):
    monitored_areas: int
    recent_analyses: int
    potential_loss_km2: float
    total_gain_km2: float = 0.0
    active_fires: int | None
    data_at: datetime | None
    fire_status: FeedStatus | None
    fire_note: str | None
    recent: list[AnalysisCard]
    trend: list[TrendPoint]


class FireCluster(BaseModel):
    id: str
    latitude: float
    longitude: float
    count: int
    severity: Literal["low", "medium", "high"]
    max_frp_mw: float | None = None
    avg_frp_mw: float | None = None
    earliest_at: datetime
    latest_at: datetime
    nearest_area: str
    nearest_distance_km: float
    suggested_geometry: PolygonInput


class ReserveRisk(BaseModel):
    id: str
    name: str
    region: str
    is_custom: bool = False
    risk_level: Literal["critical", "elevated", "watch", "clear"]
    fires_inside: int
    fires_within_10km: int
    fires_within_25km: int
    nearest_fire_km: float | None = None
    max_frp_mw: float | None = None
    geometry: PolygonInput


class FireInsights(BaseModel):
    total_fires: int
    high_severity_count: int
    peak_frp_mw: float | None = None
    feed_status: FeedStatus
    data_at: datetime | None = None
    note: str | None = None
    clusters: list[FireCluster]
    reserve_risks: list[ReserveRisk]


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: list[dict[str, str]] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class Health(BaseModel):
    status: Literal["ok"] = "ok"
