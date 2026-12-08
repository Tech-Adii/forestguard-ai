import { ArrowRight, Bookmark, ChartNoAxesCombined, MapPinned, ScanLine } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useApi, withQuery } from '../api'
import { useAuth } from '../auth'
import { ForestMap, Legend } from '../components/maps'
import { FilterBar, Heading, MapLink, Panel, State } from '../components/ui'
import type { Area, Filters, Page, Summary, WatchlistItem } from '../types'
import { day, number } from '../utils'

export function Dashboard() {
  const { token, user } = useAuth()
  const [filters, setFilters] = useState<Filters>({})
  const [chosen, setChosen] = useState<Area>()
  const summary = useApi<Summary>(withQuery('/dashboard/summary', { ...filters, type: 'forest_loss' }), token)
  const areaFeed = useApi<Page<Area>>(withQuery('/areas', { region: filters.region || '' }))
  const watchlist = useApi<Page<WatchlistItem>>(user ? '/watchlist' : null, token)
  const savedAreas = watchlist.data?.items.filter(item => !filters.region || item.region === filters.region)
  const active = areaFeed.data?.items.find(area => area.id === chosen?.id)
  const recent = summary.data?.recent ?? []
  const latestForest = recent.find(item => item.screening?.kind === 'possible_tree_cover_loss')

  return <div className="shell page">
    <Heading label="FOREST MONITORING" title="Forest change dashboard"
      action={<div className="heading-actions">
        <Link to="/reports/guacamayo-2021-2024" className="button button-light">View example <ArrowRight size={17}/></Link>
        <Link to="/analyze" className="button button-primary"><ScanLine size={17}/> New analysis</Link>
      </div>}>
      Review possible tree-cover loss and rerun a comparison as new satellite observations become available.
    </Heading>
    <FilterBar filters={filters} onChange={setFilters} include={['region', 'dates']}/>
    <State {...summary}/>
    <div className="metric-grid dashboard-metrics">
      <article className="panel metric"><div className="metric-label"><span className="metric-icon green"><MapPinned size={20}/></span>Study areas</div>
        <strong>{summary.data?.monitored_areas ?? '—'}</strong><p>Preset and watchlist boundaries</p></article>
      <article className="panel metric"><div className="metric-label"><span className="metric-icon teal"><ScanLine size={20}/></span>Saved comparisons</div>
        <strong>{summary.data?.recent_analyses ?? '—'}</strong><p>Reports in this view</p></article>
      <article className="panel metric"><div className="metric-label"><span className="metric-icon amber"><ChartNoAxesCombined size={20}/></span>Latest possible tree-cover loss</div>
        <strong>{latestForest ? number(latestForest.screening?.affected_ha ?? 0, 2) + ' ha' : '—'}</strong>
        <p>{latestForest ? <Link className="text-link" to={'/reports/' + latestForest.id}>{latestForest.title}</Link> : 'Available after a comparison with tree-cover data'}</p></article>
    </div>

    <div className="dashboard-grid">
      <Panel title="Recent comparisons" sub="Each estimate applies to the dates and boundary in its report."
        action={<Link className="text-link" to="/reports">All reports <ArrowRight size={16}/></Link>}>
        {recent.length ? <div className="analysis-list">{recent.map(item => <Link className="dashboard-report-row" key={item.id} to={'/reports/' + item.id}>
          <span><strong>{item.title}</strong><small>{item.region} · {day(item.comparison_date)}</small></span>
          <span><strong>{number(item.screening?.affected_ha ?? item.loss_km2 * 100, 2)} ha</strong>
            <small>{item.screening?.kind === 'possible_tree_cover_loss' ? 'Possible tree-cover loss' : 'Vegetation decrease'}</small></span>
          <ArrowRight size={17} aria-hidden/>
        </Link>)}</div> : !summary.loading && !summary.error && <div className="panel-body quick-start-box">
          <p>No saved comparisons match this view.</p>
          <Link to="/reports/guacamayo-2021-2024" className="text-link">Inspect the archived Guacamayo comparison <ArrowRight size={16}/></Link>
        </div>}
      </Panel>
      <Panel title="Study area map" sub="Select a boundary to start a Sentinel-2 comparison." action={<MapLink>Explore map</MapLink>}>
        <div className="panel-body compact">
          <State {...areaFeed}/>
          <ForestMap areas={areaFeed.data?.items} watchlist={savedAreas} analyses={recent} onArea={setChosen} aoi={active?.geometry}
            legend={<Legend fires={false} watchlist={!!savedAreas?.length} analyses={!!recent.length}/>}/>
          {active && <div className="selected-area"><div><strong><MapPinned size={16}/> {active.name}</strong><p>{active.description}</p></div>
            <Link className="button button-light button-small" to={'/analyze?area=' + active.id}>Analyze area <ArrowRight size={15}/></Link></div>}
        </div>
      </Panel>
    </div>

    <Panel title="Area watchlist" sub="Reuse the same boundary for another comparison.">
      <State {...watchlist}/>
      {savedAreas?.length ? <div className="analysis-list">{savedAreas.map(item => <Link className="dashboard-report-row" key={item.id} to={'/analyze?watchlist=' + item.id}>
        <Bookmark size={18} aria-hidden/><span><strong>{item.name}</strong><small>{item.region} · {number(item.area_km2 * 100, 1)} ha</small></span>
        <ArrowRight size={17} aria-hidden/>
      </Link>)}</div> : <div className="panel-body">
        {user ? <p>Save a boundary from Analyze to add it here.</p> : <Link to="/login?next=/dashboard" className="text-link">Sign in to access your watchlist <ArrowRight size={16}/></Link>}
      </div>}
    </Panel>
  </div>
}
