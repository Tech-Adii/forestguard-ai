import type { MultiPolygon, Polygon } from 'geojson'

export type Mode = 'live' | 'archive'
export type FeedStatus = 'current' | 'stale' | 'unavailable'
export type AlertType = 'fire' | 'forest_loss'
export type Severity = 'high' | 'medium' | 'low'
export type Filters = Record<string, string>
export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  mode?: Mode
  note?: string
  data_at?: string
  feed_status?: FeedStatus
}
export interface Area {
  id: string
  name: string
  region: string
  geometry: Polygon
  description: string
}
export interface CaseStudy {
  area: Area
  baseline_date: string
  comparison_date: string
  reference_url: string
  archived_report_id?: string | null
}
export interface AnalysisInput {
  title: string
  region: string
  geometry: Polygon
  baseline_date: string
  comparison_date: string
  threshold?: number
  baseline_min_ndvi?: number
  minimum_patch_ha?: number
}
export interface Screening {
  kind: 'possible_tree_cover_loss' | 'vegetation_decrease'
  method_version: string
  reference_note: string | null
  reference_coverage_percent: number | null
  grid_area_ha: number
  observed_ha: number
  reference_tree_ha: number | null
  observed_tree_ha: number | null
  tree_overlap_percent: number | null
  baseline_canopy_ha: number | null
  comparison_canopy_ha: number | null
  candidate_ha: number
  affected_ha: number
  affected_percent: number | null
  minimum_patch_ha: number
  patch_count: number
}
export interface ReviewPatch {
  id: number
  area_ha: number
  longitude: number
  latitude: number
  mean_ndvi_drop: number
  geometry: Polygon | MultiPolygon
}
export type ReviewStatus = 'needs_verification' | 'change_observed' | 'dismissed'
export interface PatchReview {
  patch_id: number
  status: ReviewStatus
  notes: string
  updated_at: string
}
export interface DriverSummary {
  category: string
  label: string
  summary: string
}
export interface AnalysisCard extends AnalysisInput {
  id: string
  created_at: string
  mode: Exclude<Mode, 'mixed'>
  source: string
  area_km2: number
  loss_km2: number
  loss_percent: number
  gain_km2?: number
  gain_percent?: number
  driver_summary?: DriverSummary | null
  screening?: Screening | null
}
export interface Scene {
  id: string
  acquired_at: string
  cloud_percent: number | null
}
export interface CanopyDistribution {
  dense_ha: number
  moderate_ha: number
  sparse_ha: number
  bare_or_water_ha: number
}
export interface BurnSeverityBreakdown {
  unburned_ha: number
  low_ha: number
  moderate_low_ha: number
  moderate_high_ha: number
  high_ha: number
}
export interface Analysis extends AnalysisCard {
  note: string | null
  method: string
  threshold: number
  baseline_min_ndvi: number
  baseline_ndvi: number
  comparison_ndvi: number
  coverage_percent: number
  confidence: string
  resolution_m: number
  limitations: string[]
  baseline_scene: Scene
  comparison_scene: Scene
  bounds: [number, number, number, number]
  before_image: string
  after_image: string
  change_image: string
  before_rgb?: string | null
  after_rgb?: string | null
  screening_image?: string | null
  review_patches?: ReviewPatch[]
  case_reference_url?: string | null
  net_change_km2?: number
  recovery_image?: string | null
  baseline_nbr?: number | null
  comparison_nbr?: number | null
  mean_dnbr?: number | null
  burn_affected_km2?: number | null
  burn_severity?: BurnSeverityBreakdown | null
  burn_image?: string | null
  baseline_ndmi?: number | null
  comparison_ndmi?: number | null
  moisture_stress_km2?: number | null
  moisture_image?: string | null
  veg_to_bare_km2?: number | null
  canopy_classes?: { baseline: CanopyDistribution; comparison: CanopyDistribution } | null
  carbon_tco2e_min?: number | null
  carbon_tco2e_max?: number | null
  severity_breakdown?: { mild_ha: number; moderate_ha: number; severe_ha: number } | null
  patch_stats?: { patch_count: number; largest_patch_ha: number; pattern: string; peak_lat: number | null; peak_lon: number | null } | null
  health_score?: { score: number; grade: string } | null
  plain_summary?: { headline: string; story: string; bullets: string[] } | null
  recommendations?: string[] | null
  fire_context?: {
    status: string
    fetched_at?: string
    fires_inside?: number
    fires_within_10km?: number
    fires_within_25km?: number
    nearest_fire_km?: number | null
    max_frp_mw?: number | null
    summary?: string
    note?: string
  } | null
}
export interface Alert {
  id: string
  title: string
  region: string
  type: AlertType
  severity: Severity
  confidence?: string
  timestamp: string
  latitude: number
  longitude: number
  source: string
  mode: Exclude<Mode, 'mixed'>
  description: string
  analysis_id?: string
  frp_mw?: number | null
}
export interface Trend {
  date: string
  title: string
  hectares: number
  mode: Mode
}
export interface Summary {
  monitored_areas: number
  recent_analyses: number
  potential_loss_km2: number
  total_gain_km2?: number
  active_fires: number | null
  data_at: string | null
  fire_status?: FeedStatus
  fire_note?: string
  recent: AnalysisCard[]
  trend: Trend[]
}
export interface WatchlistItem {
  id: string
  name: string
  region: string
  category: string
  notes: string
  created_at: string
  geometry: Polygon
  area_km2: number
}
export interface FireCluster {
  id: string
  latitude: number
  longitude: number
  count: number
  severity: Severity
  max_frp_mw?: number | null
  avg_frp_mw?: number | null
  earliest_at: string
  latest_at: string
  nearest_area: string
  nearest_distance_km: number
  suggested_geometry: Polygon
}
export type RiskLevel = 'critical' | 'elevated' | 'watch' | 'clear'
export interface ReserveRisk {
  id: string
  name: string
  region: string
  is_custom: boolean
  risk_level: RiskLevel
  fires_inside: number
  fires_within_10km: number
  fires_within_25km: number
  nearest_fire_km?: number | null
  max_frp_mw?: number | null
  geometry: Polygon
}
export interface FireInsights {
  total_fires: number
  high_severity_count: number
  peak_frp_mw?: number | null
  feed_status: FeedStatus
  data_at?: string | null
  note?: string | null
  clusters: FireCluster[]
  reserve_risks: ReserveRisk[]
}
export interface ProviderState {
  source: string
  configured: boolean
  note: string
}
export interface ProviderStatus { satellite: ProviderState; fires: ProviderState }
export interface Profile { id: number; email: string }
export interface Session { access_token: string; user: Profile }
