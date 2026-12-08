import { ArrowRight, BookOpen, Compass, Droplets, FileSpreadsheet, Flame, Leaf, ShieldAlert, Sprout, Trees, Waves, type LucideIcon } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Heading, Panel } from '../components/ui'

type Category = 'all' | 'fire' | 'forestry' | 'governance' | 'research'

interface UseCase {
  id: number
  title: string
  category: Exclude<Category, 'all'>
  stakeholder: string
  problem: string
  solution: string
  capability: string
  ctaLabel: string
  ctaTo: string
  Icon: LucideIcon
}

const USE_CASES: UseCase[] = [
  {
    id: 1,
    title: 'Active Wildfire Detection & Incident Clustering',
    category: 'fire',
    stakeholder: 'State Forest Departments & Fire Control Rooms',
    problem: 'Raw satellite fire pixels arrive as hundreds of ungrouped points, making it hard to separate isolated heat sources from active wildfire clusters.',
    solution: 'Ingests live 24-hour NASA FIRMS VIIRS NOAA-20 thermal anomalies, clusters nearby hotspots within 5 km, ranks peak Fire Radiative Power (MW), and flags clusters closest to reserves.',
    capability: 'Live FIRMS Clustering + FRP Intensity',
    ctaLabel: 'Open live alerts',
    ctaTo: '/alerts',
    Icon: Flame,
  },
  {
    id: 2,
    title: 'Protected Reserve Proximity Early Warning',
    category: 'fire',
    stakeholder: 'Wildlife Wardens & Tiger Reserve Rangers',
    problem: 'Fires starting just outside reserve borders quickly spread into core biodiversity habitats if buffer patrols are not alerted early.',
    solution: 'Scores every preset reserve (Bandipur, Nagarhole, Sirsi, Kudremukh, Kali, etc.) and custom user Watchlist polygon against live fires inside, within 10 km, and within 25 km.',
    capability: 'Critical / Elevated / Watch Risk Matrix',
    ctaLabel: 'View reserve risk board',
    ctaTo: '/dashboard',
    Icon: ShieldAlert,
  },
  {
    id: 3,
    title: 'Post-Fire Burn Severity & Scar Mapping',
    category: 'fire',
    stakeholder: 'Disaster Response Teams & Forest Ecologists',
    problem: 'Visible-light photos and NDVI alone cannot distinguish deep high-severity crown fires from mild surface grass burns.',
    solution: 'Computes Sentinel-2 SWIR Normalized Burn Ratio (dNBR = NBR_before − NBR_after) to map Unburned, Low, Moderate-Low, Moderate-High, and High severity burn zones in hectares.',
    capability: 'USGS dNBR Burn Severity + Swipe Map',
    ctaLabel: 'Run Lahaina 2023 burn study',
    ctaTo: '/analyze?area=lahaina-2023',
    Icon: Flame,
  },
  {
    id: 4,
    title: 'Illegal Logging & Encroachment Screening',
    category: 'forestry',
    stakeholder: 'Range Officers & Conservation NGOs',
    problem: 'Selective logging and boundary encroachment remove dense tree canopy without producing thermal fire signatures.',
    solution: 'Identifies high-baseline canopy (NDVI ≥ 0.50) experiencing sharp drops (≥ 0.20) without elevated dNBR burn signals and tracks transitions from vegetation to bare soil via Sentinel SCL.',
    capability: 'Driver Triage + Veg-to-Bare Transition',
    ctaLabel: 'Analyze custom boundary',
    ctaTo: '/analyze',
    Icon: Trees,
  },
  {
    id: 5,
    title: 'Pre-Fire Canopy Drought & Moisture Stress',
    category: 'forestry',
    stakeholder: 'Fire-Season Planners & Agroforestry Managers',
    problem: 'By the time leaves turn brown in NDVI, extreme wildfire susceptibility has already built up.',
    solution: 'Tracks the Normalized Difference Moisture Index (NDMI using NIR and SWIR-1) to spot foliage water loss early across dry deciduous corridors before peak fire season.',
    capability: 'SWIR NDMI Canopy Water Stress',
    ctaLabel: 'Inspect Bandipur 2019 case',
    ctaTo: '/analyze?area=bandipur-2019',
    Icon: Droplets,
  },
  {
    id: 6,
    title: 'Reforestation & Ecological Recovery Tracking',
    category: 'forestry',
    stakeholder: 'Afforestation Programs & Restoration Teams',
    problem: 'Proving that replanted or fire-damaged forest tracts are genuinely regrowing over multiple seasons requires repeatable measurement.',
    solution: 'Quantifies positive canopy regrowth hectares alongside net vegetation balance and displays a dedicated Regrowth map overlay comparing post-disturbance vs recovery dates.',
    capability: 'Regrowth Hectares + Net Canopy Shift',
    ctaLabel: 'Run Sirsi recovery study',
    ctaTo: '/analyze?area=sirsi-recovery-2023',
    Icon: Sprout,
  },
  {
    id: 7,
    title: 'Watershed & Riparian Buffer Protection',
    category: 'governance',
    stakeholder: 'Water Authorities & Hydro-Catchment Engineers',
    problem: 'Deforestation in headwater valleys triggers topsoil erosion, reservoir siltation, and dry-season stream depletion.',
    solution: 'Monitors high-rainfall Western Ghats catchments (Sharavathi Valley, Kudremukh, Brahmagiri) to flag canopy loss and bare-soil conversion threatening watershed stability.',
    capability: 'Equal-Area Catchment Screening',
    ctaLabel: 'Inspect Sharavathi catchment',
    ctaTo: '/analyze?area=sharavathi',
    Icon: Waves,
  },
  {
    id: 8,
    title: 'Carbon Stock & Climate Risk Screening (SDG 13)',
    category: 'governance',
    stakeholder: 'ESG Auditors, Carbon Projects & Sustainability Teams',
    problem: 'Estimating potential carbon emissions from disturbed forest parcels requires translating pixel changes into ground-truthable area bounds.',
    solution: 'Applies equal-area EPSG:6933 pixel weighting to convert flagged dense-canopy disturbance hectares into transparent tCO₂e screening ranges with explicit confidence caveats.',
    capability: 'IPCC-Style tCO₂e Screening Range',
    ctaLabel: 'Check saved reports',
    ctaTo: '/reports',
    Icon: Leaf,
  },
  {
    id: 9,
    title: 'Custom Reserve Watchlists & Worldwide Place Search',
    category: 'research',
    stakeholder: 'Local Communities, Panchayats & Field Biologists',
    problem: 'Monitoring cannot be limited to hardcoded parks—communities need to watch their own sacred groves, buffer zones, or study plots anywhere.',
    solution: 'Lets users search any place globally, draw polygons or upload GeoJSON boundaries, save them as persistent Watchlist Reserves, and monitor them continuously on the Explore Map.',
    capability: 'GeoJSON Upload + Personal Watchlists',
    ctaLabel: 'Open Explore map',
    ctaTo: '/map',
    Icon: Compass,
  },
  {
    id: 10,
    title: 'GIS Dispatch & Reproducible Academic Auditing',
    category: 'research',
    stakeholder: 'University Researchers, GIS Analysts & Policymakers',
    problem: 'Proprietary black-box dashboards hide exact satellite timestamps, cloud contamination, and raw boundaries needed for verification.',
    solution: 'Logs exact Sentinel-2 scene IDs, clear-pixel coverage %, methodology thresholds, and limitations—and exports analysis results as QGIS-ready GeoJSON, CSV, JSON, or Print/PDF briefings.',
    capability: 'GeoJSON / CSV / JSON / PDF Exports',
    ctaLabel: 'Read full methodology',
    ctaTo: '/about',
    Icon: FileSpreadsheet,
  },
]

const TABS: { key: Category; label: string }[] = [
  { key: 'all', label: 'All 10 use cases' },
  { key: 'fire', label: 'Fire & Disaster' },
  { key: 'forestry', label: 'Forestry & Ecology' },
  { key: 'governance', label: 'Climate & Watersheds' },
  { key: 'research', label: 'Research & GIS' },
]

export function UseCases() {
  const [tab, setTab] = useState<Category>('all')
  const visible = tab === 'all' ? USE_CASES : USE_CASES.filter(item => item.category === tab)

  return <div className="shell page">
    <Heading label="REAL-WORLD IMPACT" title="10 practical uses of ForestGuard AI"
      action={<Link to="/analyze" className="button button-primary">Launch analyzer <ArrowRight size={17}/></Link>}>
      From active wildfire triage and burn-severity mapping to watershed protection, carbon screening, and reproducible GIS exports.
    </Heading>

    <div className="layer-pills" role="tablist" aria-label="Use case categories">
      {TABS.map(item => <button key={item.key} type="button" role="tab" aria-selected={tab === item.key}
        className={'pill-button ' + (tab === item.key ? 'is-active' : '')}
        onClick={() => setTab(item.key)}>{item.label}</button>)}
    </div>

    <div className="usecase-grid">
      {visible.map(item => {
        const Icon = item.Icon
        return <Panel key={item.id} className="usecase-card">
          <div className="panel-body usecase-body">
            <div className="usecase-top">
              <span className="feature-icon"><Icon size={21}/></span>
              <span className="badge badge-live">Use case #{item.id}</span>
            </div>
            <h3>{item.title}</h3>
            <p className="usecase-stakeholder"><BookOpen size={14}/> <strong>Who uses it:</strong> {item.stakeholder}</p>
            <p className="usecase-text"><strong>Problem:</strong> {item.problem}</p>
            <p className="usecase-text"><strong>How ForestGuard helps:</strong> {item.solution}</p>
            <div className="usecase-foot">
              <span className="usecase-cap">{item.capability}</span>
              <Link to={item.ctaTo} className="text-link">{item.ctaLabel} <ArrowRight size={15}/></Link>
            </div>
          </div>
        </Panel>
      })}
    </div>
  </div>
}
