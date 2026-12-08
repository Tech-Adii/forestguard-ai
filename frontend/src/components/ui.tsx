import { AlertCircle, ArrowLeft, ArrowRight, Database, Leaf, LoaderCircle, MapPinned, SlidersHorizontal } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { ReactNode } from 'react'
import type { FeedStatus, Filters, Mode, Page } from '../types'
import { modeLabel, regions } from '../utils'

export function Brand() {
  return <Link to="/" className="brand"><span className="brand-icon"><Leaf size={21} aria-hidden /></span><span>ForestGuard<span className="brand-ai"> AI</span></span></Link>
}

export function Badge({ mode }: { mode: Mode }) {
  return <span className={'badge badge-' + mode}><span className="status-dot"/>{modeLabel(mode)}</span>
}

export function FeedBadge({ status }: { status: FeedStatus }) {
  const label = { current: 'Near real time', stale: 'Last download', unavailable: 'Feed unavailable' }[status]
  return <span className={'badge ' + (status === 'current' ? 'badge-live' : 'badge-attention')}><span className="status-dot"/>{label}</span>
}

export function Heading({ label, title, children, action }: { label?: string; title: string; children?: ReactNode; action?: ReactNode }) {
  return <div className="page-heading"><div>{label && <p className="eyebrow">{label}</p>}<h1>{title}</h1>{children && <p className="subtitle">{children}</p>}</div>{action}</div>
}

export function Panel({ title, sub, action, children, className = '' }: {
  title?: string; sub?: string; action?: ReactNode; children: ReactNode; className?: string
}) {
  return <section className={'panel ' + className}>
    {(title || action) && <header className="panel-head"><div>{title && <h2>{title}</h2>}{sub && <p>{sub}</p>}</div>{action}</header>}
    {children}
  </section>
}

export function State({ loading, error, retry, empty }: { loading?: boolean; error?: string; retry?: () => void; empty?: string }) {
  if (loading) return <div className="state" role="status"><LoaderCircle className="animate-spin" size={20} /><span>Loading data…</span></div>
  if (error) return <div className="state state-error" role="alert"><AlertCircle size={20}/><span>{error}</span>{retry && <button className="button button-small button-light" onClick={retry}>Retry</button>}</div>
  if (empty) return <div className="state"><Database size={20}/><span>{empty}</span></div>
  return null
}

export function DataNote({ children }: { children: ReactNode }) {
  return <div className="data-note"><AlertCircle size={19}/><div>{children}</div></div>
}

export function FilterBar({ filters, onChange, include, regionOptions = regions }: {
  filters: Filters; onChange: (filters: Filters) => void; include: ('type' | 'severity' | 'search' | 'region' | 'dates')[];
  regionOptions?: string[]
}) {
  const field = (key: string) => ({
    value: filters[key] || '', onChange: (event: { target: { value: string } }) => onChange({ ...filters, [key]: event.target.value }),
  })
  const has = (key: typeof include[number]) => include.includes(key)
  return <div className="filter-bar" aria-label="Filters">
    <SlidersHorizontal size={18} className="filter-icon" aria-hidden/>
    {has('search') && <label>Search<input type="search" placeholder="Analysis name or region" {...field('q')}/></label>}
    {has('region') && <label>Region<select {...field('region')}><option value="">All regions</option>{regionOptions.map(region => <option key={region}>{region}</option>)}</select></label>}
    {has('dates') && <>
      <label>From<input type="date" aria-label="From date" max={filters.date_to || undefined} {...field('date_from')}/></label>
      <label>To<input type="date" aria-label="To date" min={filters.date_from || undefined} {...field('date_to')}/></label>
    </>}
    {has('type') && <label>Alert type<select {...field('type')}><option value="">All alerts</option><option value="forest_loss">Vegetation loss</option><option value="fire">Fire detections</option></select></label>}
    {has('severity') && <label>Severity<select {...field('severity')}><option value="">All levels</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select></label>}
    {Object.values(filters).some(Boolean) && <button type="button" className="text-button filter-clear" onClick={() => onChange({})}>Clear filters</button>}
  </div>
}

export function Pagination({ data, setPage }: { data: Page<unknown>; setPage: (page: number) => void }) {
  const last = Math.max(1, Math.ceil(data.total / data.page_size))
  if (last === 1) return null
  return <div className="pagination">
    <span>Page {data.page} of {last}</span>
    <button className="button button-small button-light" disabled={data.page <= 1} onClick={() => setPage(data.page - 1)}><ArrowLeft size={15}/> Previous</button>
    <button className="button button-small button-light" disabled={data.page >= last} onClick={() => setPage(data.page + 1)}>Next <ArrowRight size={15}/></button>
  </div>
}

export function MapLink({ children }: { children: ReactNode }) {
  return <Link to="/map" className="text-link"><MapPinned size={16}/>{children}<ArrowRight size={15}/></Link>
}
