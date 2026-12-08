import { ArrowLeft, ArrowRight, ChevronDown, Download, FileText, Printer, ScanLine } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { download, useApi, withQuery } from '../api'
import { useAuth } from '../auth'
import { Result } from '../components/result'
import { Badge, FilterBar, Heading, Pagination, Panel, State } from '../components/ui'
import type { Analysis, AnalysisCard, Filters, Page } from '../types'
import { day, number } from '../utils'

interface FollowUp {
  id: string
  acquired_at: string
  affected_ha: number
  observed_ha: number
  observed_tree_ha: number | null
}

function ComparisonHistory({ item }: { item: Analysis }) {
  const { token } = useAuth()
  const history = useApi<FollowUp[]>(item.mode === 'live' && item.screening ? '/analyses/' + item.id + '/history' : null, token)
  if (item.mode !== 'live' || !item.screening) return null
  const tree = item.screening.kind === 'possible_tree_cover_loss'
  return <Panel title="Follow-up history" sub={'Comparisons using the same boundary, settings, and ' + day(item.baseline_scene.acquired_at) + ' baseline.'}>
    <State {...history}/>
    {history.data && <div className="panel-body">
      <div className="table-scroll"><table className="history-table">
        <thead><tr><th scope="col">Comparison acquisition</th><th scope="col">Affected area</th><th scope="col">{tree ? 'Reference trees observed' : 'Overlapping area'}</th></tr></thead>
        <tbody>{history.data.map(point => <tr key={point.id}>
          <th scope="row">{point.id === item.id ? day(point.acquired_at) : <Link className="text-link" to={'/reports/' + point.id}>{day(point.acquired_at)}</Link>}</th>
          <td>{number(point.affected_ha, 2)} ha</td><td>{number(point.observed_tree_ha ?? point.observed_ha, 2)} ha</td>
        </tr>)}</tbody>
      </table></div>
      <p className="micro-copy">Compare observed area before interpreting a change in affected hectares. Cloud and shadow gaps may vary between acquisitions.</p>
    </div>}
  </Panel>
}

export function Reports() {
  const { token, user } = useAuth()
  const [filters, setFilters] = useState<Filters>({})
  const [page, setPage] = useState(1)
  const list = useApi<Page<AnalysisCard>>(withQuery('/analyses', { ...filters, page: String(page) }), token)
  return <div className="shell page">
    <Heading label="ANALYSIS ARCHIVE" title="Reports" action={<Link to="/analyze" className="button button-primary"><ScanLine size={17}/> New analysis</Link>}>
      Review saved comparisons, revisit a boundary, or download mapped evidence.
    </Heading>
    <FilterBar filters={filters} onChange={values => { setFilters(values); setPage(1) }} include={['search', 'region', 'dates']}/>
    <Link className="text-link" to="/reports/guacamayo-2021-2024">Open the public Guacamayo case study <ArrowRight size={16}/></Link>
    <Panel title="Saved reports" sub={list.data && user ? list.data.total + ' matching reports' : undefined}
      action={!user && <Link to="/login?next=/reports" className="text-link">Sign in for your reports <ArrowRight size={16}/></Link>}>
      <State {...list} empty={list.data?.total === 0 ? user ? 'No saved satellite analyses match these filters.' : 'Sign in to view your saved satellite analyses.' : undefined}/>
      <div className="analysis-list">{list.data?.items.map(item => <Link className="analysis-row" key={item.id} to={'/reports/' + item.id}>
        <span className="feature-icon"><FileText size={19}/></span><span><strong>{item.title}</strong>
          <small>{item.region} · {day(item.baseline_date)} to {day(item.comparison_date)}</small></span>
        <span className="row-area">{number(item.screening?.affected_ha ?? item.loss_km2 * 100, 2)} ha
          <small>{item.screening?.kind === 'possible_tree_cover_loss' ? 'Possible tree loss' : 'Vegetation decrease'}</small></span>
        <Badge mode={item.mode}/><ArrowRight className="row-arrow" size={17}/>
      </Link>)}</div>
      {list.data && <Pagination data={list.data} setPage={setPage}/>}
    </Panel>
  </div>
}

export function Report() {
  const { token, user } = useAuth()
  const { id = '' } = useParams()
  const detail = useApi<Analysis>('/analyses/' + encodeURIComponent(id), token)
  const [exporting, setExporting] = useState<string>()
  const [exportOpen, setExportOpen] = useState(false)
  const [error, setError] = useState('')
  const item = detail.data

  async function exportAs(format: 'csv' | 'json' | 'geojson' | 'patches') {
    setExporting(format)
    setError('')
    try {
      await download(id, format, token)
      setExportOpen(false)
    }
    catch (failure) { setError((failure as Error).message) }
    finally { setExporting(undefined) }
  }

  return <div className="shell page print-report">
    <Link className="text-link back-link" to="/reports"><ArrowLeft size={16}/> All reports</Link>
    <Heading label="ANALYSIS REPORT" title={item?.title || 'Analysis report'}
      action={item && <div className="heading-actions">
        <Link className="button button-light" to={'/analyze?from=' + encodeURIComponent(item.id)}><ScanLine size={17}/> {item.mode === 'archive' ? 'Compare with live data' : 'Run follow-up'}</Link>
        <details className="export-menu" open={exportOpen} onToggle={event => setExportOpen(event.currentTarget.open)}
          onKeyDown={event => {
            if (event.key === 'Escape') {
              setExportOpen(false)
              event.currentTarget.querySelector('summary')?.focus()
            }
          }}>
          <summary className="button button-primary"><Download size={17}/> Export <ChevronDown size={14}/></summary>
          <div className="export-options" aria-label="Report export formats">
            {item.screening && <button disabled={!!exporting} onClick={() => exportAs('patches')}>{exporting === 'patches' ? 'Exporting…' : 'Patches GeoJSON'}</button>}
            <button disabled={!!exporting} onClick={() => exportAs('geojson')}>{exporting === 'geojson' ? 'Exporting…' : 'Boundary GeoJSON'}</button>
            <button disabled={!!exporting} onClick={() => exportAs('csv')}>{exporting === 'csv' ? 'Exporting…' : 'CSV'}</button>
            <button disabled={!!exporting} onClick={() => exportAs('json')}>{exporting === 'json' ? 'Exporting…' : 'JSON'}</button>
            <button onClick={() => { setExportOpen(false); window.print() }}><Printer size={16}/> Print / PDF</button>
          </div>
        </details>
      </div>}>
      {item && (item.mode === 'archive' ? item.region + ' · Archived case study' : item.region + ' · Saved ' + day(item.created_at))}
    </Heading>
    <State {...detail}/>
    <State error={error}/>
    {detail.error && !user && <Link to={'/login?next=' + encodeURIComponent('/reports/' + id)} className="text-link">Sign in to access a private report <ArrowRight size={16}/></Link>}
    {item && <Result key={item.id} item={item} reviewToken={token}/>}
    {item && <ComparisonHistory item={item}/>}
  </div>
}
