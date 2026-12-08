import { ArrowRight, FileCheck2, Layers3, Leaf, MapPinned, ScanLine, Trees } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useApi } from '../api'
import { Heading, Panel, State } from '../components/ui'
import type { ProviderStatus } from '../types'

const workflow = [
  { Icon: MapPinned, title: 'Choose a boundary', text: 'Select a reserve, draw an area on the map, or upload a GeoJSON boundary.' },
  { Icon: Layers3, title: 'Compare two dates', text: 'Check the actual Sentinel-2 acquisitions and see where greenness fell in areas mapped as tree cover.' },
  { Icon: FileCheck2, title: 'Review affected patches', text: 'Inspect the largest patches, record evidence, and export mapped polygons for field or GIS work.' },
]

export function Home() {
  return <>
    <section className="hero">
      <div className="shell hero-inner">
        <div className="hero-content">
          <p className="hero-kicker"><span/> SENTINEL-2 FOREST MONITORING</p>
          <h1>See where forests<br/> <em>are changing.</em></h1>
          <p className="hero-subtitle">Compare satellite observations, map possible tree-cover loss, and measure the affected area in hectares.</p>
          <div className="hero-actions">
            <Link className="button button-hero" to="/analyze"><ScanLine size={18}/> Start an analysis <ArrowRight size={18}/></Link>
            <Link className="button button-glass" to="/reports/guacamayo-2021-2024">Open the Guacamayo case study</Link>
          </div>
        </div>
      </div>
      <a className="hero-credit" href="https://commons.wikimedia.org/wiki/File:Forests_of_the_Western_Ghats_Karnataka.jpg">Western Ghats photo by Naik2408 · CC BY-SA 4.0</a>
    </section>
    <div className="shell home-body">
      <section className="home-sources" aria-label="Satellite data and report">
        <div><Layers3/><span><strong>Copernicus Sentinel-2</strong><small>Before-and-after observations</small></span></div>
        <div><Trees/><span><strong>ESA WorldCover</strong><small>2021 tree-cover reference</small></span></div>
        <div><FileCheck2/><span><strong>Reviewable evidence</strong><small>Patch locations, areas, and GIS exports</small></span></div>
      </section>
      <section className="workflow">
        <h2>From satellite comparison to field review</h2>
        <div className="workflow-grid">{workflow.map(({ Icon, title, text }) => <article className="panel workflow-card" key={title}>
          <span className="feature-icon"><Icon size={23}/></span><h3>{title}</h3><p>{text}</p></article>)}</div>
      </section>
      <section className="goals-band">
        <div><h2>Track forest change over time</h2>
          <p>Save a study boundary and use the same baseline for follow-up reports. Compare flagged areas and cloud-free coverage before planning a field check.</p>
          <div className="hero-actions"><Link className="button button-primary" to="/dashboard">Open dashboard <ArrowRight size={17}/></Link></div>
        </div>
        <div className="goal-group">
          <a href="https://sdgs.un.org/goals/goal15"><span><Trees size={21}/> SDG 15 · Life on Land</span></a>
          <a href="https://sdgs.un.org/goals/goal13"><span><Leaf size={21}/> SDG 13 · Climate Action</span></a>
        </div>
      </section>
    </div>
  </>
}

export function About() {
  const providers = useApi<ProviderStatus>('/providers/status')
  return <div className="shell page">
    <Heading title="Methodology">How ForestGuard AI screens for possible tree-cover loss and makes each estimate traceable.</Heading>
    <div className="about-grid">
      <Panel title="Which images are compared?">
        <div className="panel-body prose-block">
          <p>ForestGuard searches for two ordered Sentinel-2 Level-2A acquisitions within 10 days of the dates you request. The public Earth Search route selects tiles with at most 35% tile cloud cover and at least 98% coverage of the study bounds. Draw a smaller area if it straddles multiple tiles.</p>
          <p>Both observations are aligned to one grid. Scene classification retains usable land pixels on both dates (SCL 4 and 5). Comparisons with less than 15% overlap are rejected. The report shows catalog cloud cover and clear overlap inside the boundary separately.</p>
        </div>
      </Panel>
      <Panel title="What qualifies as possible tree-cover loss?">
        <div className="panel-body prose-block">
          <p className="formula">NDVI = (near-infrared − red) / (near-infrared + red)</p>
          <p>By default, a pixel must overlap ESA WorldCover 2021 tree cover, start at NDVI ≥ 0.50, fall by at least 0.20, and finish below 0.50. Edge-connected patches must cover at least 0.5 hectares. Advanced settings let users change all three thresholds.</p>
          <p>These rules use a fixed reference and observed greenness. Plantations, clear-cutting, fire, drought and seasonal change can produce similar signals. If the baseline predates 2021 or WorldCover is unavailable, the report shows the broader vegetation-decrease screen.</p>
          <p><a className="text-link" href="https://esa-worldcover.org/en/data-access">ESA WorldCover data and documentation</a></p>
        </div>
      </Panel>
      <Panel title="How are hectares and percentages calculated?">
        <div className="panel-body prose-block">
          <p>Affected hectares are the sum of the latitude-adjusted areas of cells in qualifying patches. The grid targets 10 m and can get coarser for larger areas. Its effective resolution appears on the report.</p>
          <p>For possible tree-cover loss, the denominator is reference tree cover above the baseline threshold and visible on both dates. The broader vegetation screen uses all clear overlap. The report shows observations, masked area, and patch filtering so readers can reproduce its interpretation.</p>
        </div>
      </Panel>
      <Panel title="How can a reviewer verify the result?">
        <div className="panel-body prose-block">
          <p>Check the acquisition IDs, compare available natural-color images, inspect the ranked patches, and use a same-season follow-up or field evidence to verify persistence. Export the largest 25 polygons for GIS review. The total affected area includes every patch that passed screening.</p>
          <p>Area screening supports SDG 15 target 15.2 and gives conservation teams evidence for monitoring. Forest change also informs SDG 13 discussions on carbon and climate. The report uses project-specific estimates of change.</p>
          <p><a className="text-link" href="https://sdgs.un.org/goals/goal15">UN Goal 15</a> · <a className="text-link" href="https://sdgs.un.org/goals/goal13">UN Goal 13</a></p>
        </div>
      </Panel>
      <Panel title="Data sources and availability">
        <div className="panel-body prose-block">
          <State {...providers}/>
          {providers.data && Object.values(providers.data).map(source => <div className="source-row" key={source.source}><strong>{source.source}</strong>
            <span className={'badge ' + (source.configured ? 'badge-live' : 'badge-attention')}>{source.configured ? 'Configured' : 'Setup required'}</span><p>{source.note}</p></div>)}
          <p>NASA FIRMS provides near-real-time thermal context for Karnataka. To investigate a historical change, use evidence from the acquisition period.</p>
        </div>
      </Panel>
      <Panel title="Reproduce the example">
        <div className="panel-body prose-block">
          <p>The bundled Guacamayo case uses observations from 23 July 2021 and 22 July 2024. It runs without an account or a live satellite connection. The MAAP regional study discusses documented deforestation in the same region.</p>
          <Link className="text-link" to="/reports/guacamayo-2021-2024">Open the Guacamayo case study <ArrowRight size={16}/></Link>
        </div>
      </Panel>
    </div>
  </div>
}
