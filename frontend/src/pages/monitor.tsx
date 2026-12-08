import { ArrowRight, Bookmark, Flame, Layers3, MapPin, ScanLine, Trash2, Trees, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, useApi, withQuery } from '../api'
import { useAuth } from '../auth'
import { ForestMap, hotspotAnalyzeLink, Legend } from '../components/maps'
import { Badge, FeedBadge, DataNote, FilterBar, Heading, Pagination, Panel, State } from '../components/ui'
import type { Alert, AnalysisCard, Area, Filters, FireInsights, Page, WatchlistItem } from '../types'
import { number, stamp } from '../utils'

function AlertDialog({ alert, onClose }: { alert?: Alert; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const element = dialog.current
    if (alert && element && !element.open) element.showModal()
    if (!alert && element?.open) element.close()
  }, [alert])
  return <dialog ref={dialog} className="alert-dialog" onClose={onClose} aria-labelledby="alert-title">
    {alert && <>
      <header><span className={'feature-icon ' + (alert.type === 'fire' ? 'amber' : '')}>{alert.type === 'fire' ? <Flame size={21}/> : <Trees size={21}/>}</span>
        <form method="dialog"><button className="icon-button" aria-label="Close alert"><X size={21}/></button></form></header>
      <h2 id="alert-title">{alert.title}</h2><p>{alert.description}</p><Badge mode={alert.mode}/>
      <dl><dt>Region</dt><dd>{alert.region}</dd><dt>Detected or logged</dt><dd>{stamp(alert.timestamp)}</dd>
        <dt>Latitude, longitude</dt><dd>{alert.latitude.toFixed(5)}, {alert.longitude.toFixed(5)}</dd><dt>Severity</dt><dd className={'severity ' + alert.severity}>{alert.severity}</dd>
        <dt>Confidence</dt><dd>{alert.confidence || 'Unavailable'}</dd><dt>Source</dt><dd>{alert.source}</dd>
        {alert.frp_mw != null && <><dt>Fire radiative power</dt><dd>{alert.frp_mw.toFixed(1)} MW</dd></>}</dl>
      {alert.analysis_id && <Link to={'/reports/' + alert.analysis_id} className="button button-primary">Open analysis <ArrowRight size={17}/></Link>}
      {alert.type === 'fire' && <Link to={hotspotAnalyzeLink(alert.longitude, alert.latitude, `Hotspot impact · ${alert.region}`, alert.region)}
        className="button button-primary"><ScanLine size={17}/> Analyze satellite impact around hotspot</Link>}
    </>}
  </dialog>
}

export function Alerts() {
  const { token } = useAuth()
  const [filters, setFilters] = useState<Filters>({})
  const [page, setPage] = useState(1)
  const [view, setView] = useState<'detections' | 'clusters'>('detections')
  const [selected, setSelected] = useState<Alert>()
  const feed = useApi<Page<Alert>>(withQuery('/alerts', { ...filters, page: String(page) }), token, 60_000)
  const insights = useApi<FireInsights>('/fires/insights', token, 60_000)
  const data = feed.data
  return <div className="shell page">
    <Heading label="MONITORING WORKSPACE" title="Alerts and detections" action={data?.feed_status && <FeedBadge status={data.feed_status}/>}>
      Review live thermal hotspots, 5 km spatial fire clusters, and estimated vegetation decreases.
    </Heading>
    <div className="dashboard-tools">
      <FilterBar filters={filters} onChange={values => { setFilters(values); setPage(1) }} include={['region', 'dates', 'severity', 'type']}/>
      <div className="layer-pills" role="group" aria-label="Alert feed view">
        <button type="button" className={'pill-button ' + (view === 'detections' ? 'is-active' : '')} onClick={() => setView('detections')}>All detections</button>
        <button type="button" className={'pill-button ' + (view === 'clusters' ? 'is-active' : '')} onClick={() => setView('clusters')}>
          Fire clusters ({insights.data?.clusters.length ?? '—'})
        </button>
      </div>
    </div>
    {data?.note && <DataNote>{data.note}</DataNote>}
    {view === 'clusters' ? <Panel title="Active fire clusters (5 km radius)"
      sub={insights.data ? `${insights.data.clusters.length} clustered incidents across ${insights.data.total_fires} detections` : undefined}
      action={insights.data?.peak_frp_mw != null && <span className="micro-copy">Peak FRP {insights.data.peak_frp_mw.toFixed(1)} MW</span>}>
      <div className="panel-body">
        <State {...insights} empty={insights.data?.clusters.length === 0 ? 'No active fire clusters in the last 24 hours.' : undefined}/>
        {insights.data && insights.data.clusters.length > 0 && <div className="cluster-list">
          {insights.data.clusters.map(cluster => <div className="cluster-row" key={cluster.id}>
            <div>
              <strong>{cluster.count} {cluster.count === 1 ? 'detection' : 'detections'} · Near {cluster.nearest_area}</strong>
              <small>{cluster.latitude.toFixed(3)}, {cluster.longitude.toFixed(3)} · {number(cluster.nearest_distance_km, 1)} km to reserve · {cluster.max_frp_mw != null ? `Max ${cluster.max_frp_mw.toFixed(1)} MW` : 'FRP unavailable'} · Latest {stamp(cluster.latest_at)}</small>
            </div>
            <span className={'severity ' + cluster.severity}>{cluster.severity}</span>
            <Link className="button button-light button-small"
              to={hotspotAnalyzeLink(cluster.longitude, cluster.latitude, `Fire impact · ${cluster.nearest_area}`, cluster.nearest_area)}>
              Analyze burn <ArrowRight size={15}/>
            </Link>
          </div>)}
        </div>}
      </div>
    </Panel> : <Panel title="Detection feed" sub={data?.feed_status === 'unavailable' ? 'Fire data unavailable' : data ? data.total + ' matching alerts' : undefined}
      action={data?.data_at && <span className="micro-copy">FIRMS fetched {stamp(data.data_at)}</span>}>
      <State {...feed} empty={data?.total === 0 && data.feed_status !== 'unavailable' ? 'No alerts match these filters.' : undefined}/>
      {data && <div className="analysis-list">{data.items.map(alert =>
        <button className="analysis-row alert-row" key={alert.id} onClick={() => setSelected(alert)}>
          <span className={'feature-icon ' + (alert.type === 'fire' ? 'amber' : '')}>{alert.type === 'fire' ? <Flame size={19}/> : <Trees size={19}/>}</span>
          <span><strong>{alert.title}</strong><small>{alert.region} · {stamp(alert.timestamp)}</small><small>{alert.source}</small></span>
          <span className={'severity ' + alert.severity}>{alert.severity}</span><Badge mode={alert.mode}/><ArrowRight className="row-arrow" size={17}/>
        </button>)}</div>}
      {data && <Pagination data={data} setPage={setPage}/>}
    </Panel>}
    <AlertDialog alert={selected} onClose={() => setSelected(undefined)}/>
  </div>
}

export function Explore() {
  const { token, user } = useAuth()
  const [layers, setLayers] = useState({ areas: true, watchlist: true, analyses: true, clusters: true, fires: true })
  const [selected, setSelected] = useState<Alert>()
  const areas = useApi<Page<Area>>(layers.areas ? '/areas' : null)
  const watchlist = useApi<Page<WatchlistItem>>(user && layers.watchlist ? '/watchlist' : null, token)
  const analyses = useApi<Page<AnalysisCard>>(layers.analyses ? '/analyses?page_size=100' : null, token)
  const fires = useApi<Page<Alert>>(layers.fires ? '/fires?page_size=100' : null, null, 60_000)
  const insights = useApi<FireInsights>(layers.clusters ? '/fires/insights' : null, token, 60_000)
  const items = [
    ['areas', 'Study boundaries', Trees],
    ['watchlist', 'My watchlist', Bookmark],
    ['analyses', 'Saved analyses', Layers3],
    ['clusters', 'Fire clusters', Flame],
    ['fires', 'Fire detections', Flame],
  ] as const

  async function removeWatch(id: string) {
    if (!token) return
    await api('/watchlist/' + encodeURIComponent(id), token, { method: 'DELETE' })
    watchlist.retry()
  }

  return <div className="shell page explore-page">
    <Heading label="MONITORING WORKSPACE" title="Explore map"
      action={<Link to="/analyze" className="button button-primary"><ScanLine size={17}/> Draw & monitor area</Link>}>
      Toggle layers, inspect 5 km fire clusters, manage your saved watchlist reserves, and click any point to analyze.
    </Heading>
    <Panel title="Western Ghats monitoring map" action={fires.data?.feed_status && <FeedBadge status={fires.data.feed_status}/>}>
      <div className="panel-body map-tools">
        <div className="layer-toggles" aria-label="Map layers">
          {items.map(([key, name, Icon]) => <label className="checkbox" key={key}><input type="checkbox" checked={layers[key]}
            onChange={event => { const checked = event.target.checked; setLayers(current => ({ ...current, [key]: checked })) }}/><Icon size={15}/>{name}</label>)}
        </div>
        <State {...areas}/><State {...analyses}/><State {...fires}/>
        {fires.data?.note && <DataNote>{fires.data.note}</DataNote>}
        <ForestMap className="explore-map" areas={layers.areas ? areas.data?.items : undefined}
          watchlist={layers.watchlist ? watchlist.data?.items : undefined}
          clusters={layers.clusters ? insights.data?.clusters : undefined}
          analyses={layers.analyses ? analyses.data?.items : undefined} alerts={layers.fires ? fires.data?.items : undefined}
          onAlert={setSelected} legend={<Legend {...layers}/>}/>
        {((analyses.data?.total || 0) > 100 || (fires.data?.total || 0) > 100) && <p className="micro-copy"><MapPin size={15}/> The map shows up to 100 recent records per layer. <Link to="/reports">Open reports</Link> or <Link to="/alerts">browse alerts</Link> for all records.</p>}
      </div>
    </Panel>
    {user && <Panel title="My Watchlist Reserves" sub="Custom areas tracked for live fire-proximity alerts"
      action={<Link to="/analyze" className="text-link">Add area in Analyze <ArrowRight size={15}/></Link>}>
      <div className="panel-body">
        <State {...watchlist} empty={watchlist.data?.total === 0 ? 'No custom watchlist reserves yet. Draw or upload a GeoJSON boundary in Analyze and click "Save to Watchlist".' : undefined}/>
        {watchlist.data && watchlist.data.items.length > 0 && <div className="risk-list">
          {watchlist.data.items.map(item => <div className="risk-row" key={item.id}>
            <div><strong>{item.name}</strong><small>{item.region} · {item.category} · {number(item.area_km2 * 100, 1)} ha</small></div>
            <Link className="button button-light button-small" to={'/analyze?watchlist=' + item.id}>Analyze</Link>
            <button type="button" className="icon-button" aria-label={`Remove ${item.name} from watchlist`} onClick={() => void removeWatch(item.id)}>
              <Trash2 size={17}/>
            </button>
          </div>)}
        </div>}
      </div>
    </Panel>}
    <AlertDialog alert={selected} onClose={() => setSelected(undefined)}/>
  </div>
}
