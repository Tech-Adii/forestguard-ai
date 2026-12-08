import { ArrowRight, BookmarkPlus, CheckCircle2, FileUp, LoaderCircle, MapPin, PencilLine, ScanLine, Search, SlidersHorizontal } from 'lucide-react'
import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import type { Polygon } from 'geojson'
import { api, useApi } from '../api'
import { useAuth } from '../auth'
import { ForestMap } from '../components/maps'
import { Result } from '../components/result'
import { Badge, DataNote, Heading, Panel, State } from '../components/ui'
import type { Analysis, AnalysisInput, Area, CaseStudy, Page, ProviderStatus, WatchlistItem } from '../types'
import { closePolygon, daysAgo, parseArea, today } from '../utils'

export function Analyze() {
  const auth = useAuth()
  const location = useLocation()
  const [params] = useSearchParams()
  const [title, setTitle] = useState('')
  const [region, setRegion] = useState('Custom area')
  const [areaId, setAreaId] = useState('')
  const [aoi, setAoi] = useState<Polygon>()
  const [areaText, setAreaText] = useState('')
  const [drawing, setDrawing] = useState(false)
  const [points, setPoints] = useState<[number, number][]>([])
  const [baseline, setBaseline] = useState(daysAgo(395))
  const [comparison, setComparison] = useState(daysAgo(30))
  const [threshold, setThreshold] = useState(0.20)
  const [baselineMin, setBaselineMin] = useState(0.50)
  const [minimumPatch, setMinimumPatch] = useState('0.5')
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [placeQuery, setPlaceQuery] = useState('')
  const [searchingPlace, setSearchingPlace] = useState(false)
  const [centerTarget, setCenterTarget] = useState<{ lat: number; lon: number; zoom?: number; key: number }>()
  const [watchSaved, setWatchSaved] = useState('')
  const [watchSaving, setWatchSaving] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<Analysis>()
  const [started, setStarted] = useState<number>()
  const [elapsed, setElapsed] = useState(0)
  const areas = useApi<Page<Area>>('/areas')
  const watchlist = useApi<Page<WatchlistItem>>(auth.user ? '/watchlist' : null, auth.token)
  const provider = useApi<ProviderStatus>('/providers/status')
  const caseStudies = useApi<CaseStudy[]>('/case-studies')
  const archivedStudy = caseStudies.data?.find(item => item.archived_report_id)
  const fromId = params.get('from')
  const previous = useApi<Analysis>(fromId && !auth.checking ? '/analyses/' + encodeURIComponent(fromId) : null, auth.token)
  const seeded = params.get('area')
  const seededWatch = params.get('watchlist')
  const seededGeo = params.get('geometry')
  const seededStudy = caseStudies.data?.find(item => item.area.id === seeded)
  const seededArea = seededStudy?.area || areas.data?.items.find(area => area.id === seeded)
  const seededWatchItem = watchlist.data?.items.find(item => item.id === seededWatch)
  const [lastSeedKey, setLastSeedKey] = useState('')

  function setGeometry(polygon: Polygon) {
    setAoi(polygon)
    setAreaText(JSON.stringify(polygon, null, 2))
    setDrawing(false)
    setPoints([])
    setError('')
    setWatchSaved('')
  }

  function pickArea(area: Area, study?: CaseStudy) {
    setAreaId(area.id)
    setTitle(area.name + ' comparison')
    setRegion(area.region)
    setGeometry(area.geometry)
    if (study) {
      setBaseline(study.baseline_date)
      setComparison(study.comparison_date)
    }
  }

  useEffect(() => {
    const key = params.toString()
    if (!key || key === lastSeedKey) return
    if (previous.data) {
      const report = previous.data
      setTitle(report.title)
      setRegion(report.region)
      setAreaId('')
      setGeometry(report.geometry)
      setBaseline(report.baseline_date)
      setComparison(report.comparison_date)
      setThreshold(report.threshold)
      setBaselineMin(report.baseline_min_ndvi)
      setMinimumPatch(String(report.screening?.minimum_patch_ha ?? 0.5))
      setLastSeedKey(key)
    } else if (seededArea) {
      pickArea(seededArea, seededStudy)
      setLastSeedKey(key)
    } else if (seededWatchItem) {
      pickArea({ id: seededWatchItem.id, name: seededWatchItem.name, region: seededWatchItem.region,
        geometry: seededWatchItem.geometry, description: seededWatchItem.notes })
      setLastSeedKey(key)
    } else if (seededGeo) {
      try {
        const parsed = parseArea(decodeURIComponent(seededGeo))
        setAreaId('')
        setTitle(params.get('title') || 'Hotspot vegetation impact')
        setRegion(params.get('region') || 'Custom area')
        setGeometry(parsed)
        setBaseline(daysAgo(60))
        setComparison(today())
        setLastSeedKey(key)
      } catch (failure) { setError((failure as Error).message) }
    }
  }, [seededArea, seededStudy, seededWatchItem, seededGeo, lastSeedKey, params, previous.data])

  useEffect(() => {
    if (started === undefined) return
    setElapsed(0)
    const timer = window.setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [started])

  useEffect(() => {
    if (result) document.getElementById('analysis-results')?.focus()
  }, [result])

  function custom() {
    setAreaId('')
    setRegion('Custom area')
  }

  function applyArea() {
    try {
      setGeometry(parseArea(areaText))
      custom()
    } catch (failure) { setError((failure as Error).message) }
  }

  async function uploadGeoJson(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file) return
    try {
      const content = await file.text()
      const polygon = parseArea(content)
      setGeometry(polygon)
      custom()
      if (!title) setTitle(file.name.replace(/\.(geo)?json$/i, '') + ' comparison')
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      event.target.value = ''
    }
  }

  async function jumpToPlace() {
    const query = placeQuery.trim()
    if (!query) return
    setSearchingPlace(true)
    setError('')
    try {
      const response = await fetch(`https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(query)}`)
      const hits = await response.json() as { lat: string; lon: string; display_name: string }[]
      if (!hits.length) throw new Error(`No location found for "${query}".`)
      setCenterTarget({ lat: Number(hits[0].lat), lon: Number(hits[0].lon), zoom: 12, key: Date.now() })
    } catch (failure) {
      setError((failure as Error).message || 'Location search failed.')
    } finally {
      setSearchingPlace(false)
    }
  }

  async function saveToWatchlist() {
    if (!auth.user || !auth.token) return
    setWatchSaving(true)
    setError('')
    setWatchSaved('')
    try {
      const geometry = parseArea(areaText)
      await api<WatchlistItem>('/watchlist', auth.token, {
        method: 'POST',
        body: JSON.stringify({
          name: (title || 'Monitored forest reserve').slice(0, 120),
          region: region || 'Custom area',
          category: 'Protected Reserve',
          notes: 'Saved from Analyze workspace',
          geometry,
        }),
      })
      setWatchSaved('Saved to your Watchlist reserves for live fire-proximity tracking.')
      watchlist.retry()
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setWatchSaving(false)
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    if (!auth.user) return
    if (comparison <= baseline) {
      setError('The comparison date must be after the baseline date.')
      return
    }
    try {
      const geometry = parseArea(areaText)
      const input: AnalysisInput = {
        title, region, geometry, baseline_date: baseline, comparison_date: comparison,
        threshold, baseline_min_ndvi: baselineMin, minimum_patch_ha: Number(minimumPatch),
      }
      setResult(undefined)
      setStarted(Date.now())
      setAoi(geometry)
      setResult(await api<Analysis>('/analyses', auth.token, { method: 'POST', body: JSON.stringify(input) }))
    } catch (failure) { setError((failure as Error).message) }
    finally { setStarted(undefined) }
  }

  const signIn = '/login?next=' + encodeURIComponent(location.pathname + location.search)
  const pending = started !== undefined
  return <div className="shell page">
    <Heading label="SATELLITE COMPARISON" title="Analyze forest change">
      Compare two Sentinel-2 observations to map possible tree-cover loss and calculate its area in hectares.
    </Heading>
    <State {...previous}/>
    {previous.data && <DataNote>Choose a new comparison date to check the same boundary and baseline. Your follow-up will be saved as a separate report.</DataNote>}
    <State {...provider}/>
    {provider.data && <DataNote><strong>{provider.data.satellite.source}.</strong> {provider.data.satellite.note}</DataNote>}
    <State error={caseStudies.error} retry={caseStudies.retry}/>
    {caseStudies.data && <Panel title="Satellite case studies" sub="Load study boundaries and acquisition dates into the form."
      action={archivedStudy && <Link className="button button-light" to={'/reports/' + archivedStudy.archived_report_id}>
        View Guacamayo example <ArrowRight size={17}/></Link>}>
      <div className="panel-body case-strip">
        {caseStudies.data.map(study => <button type="button" key={study.area.id}
          className={'case-chip ' + (areaId === study.area.id ? 'is-active' : '')}
          onClick={() => pickArea(study.area, study)}>
          <strong>{study.area.name}</strong>
          <small>{study.baseline_date} → {study.comparison_date}</small>
        </button>)}
      </div>
    </Panel>}
    <form className="analyze-grid" onSubmit={submit}>
      <Panel title="Study area" sub="Select a reserve, search any forest worldwide, draw a polygon, or upload GeoJSON.">
        <div className="panel-body form-stack">
          <div className="place-search">
            <input type="search" aria-label="Find a place on the map" value={placeQuery} onChange={e => setPlaceQuery(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void jumpToPlace() } }}
              placeholder="Jump map to any forest, park, or town (e.g. Bandipur, Wayanad, Maui)"/>
            <button type="button" className="button button-light button-small" disabled={searchingPlace} onClick={jumpToPlace}>
              <Search size={15}/> {searchingPlace ? 'Searching…' : 'Locate'}
            </button>
          </div>
          <label>Preset reserve or watchlist<select value={areaId} onChange={event => {
            const val = event.target.value
            const study = caseStudies.data?.find(item => item.area.id === val)
            if (study) { pickArea(study.area, study); return }
            const area = areas.data?.items.find(item => item.id === val)
            if (area) { pickArea(area); return }
            const watch = watchlist.data?.items.find(item => item.id === val)
            if (watch) { pickArea({ id: watch.id, name: watch.name, region: watch.region, geometry: watch.geometry, description: watch.notes }); return }
            custom()
          }}><option value="">Custom area</option>
          {areas.data?.items.map(area => <option value={area.id} key={area.id}>{area.name} · {area.region}</option>)}
          {watchlist.data?.items.length ? <optgroup label="My Watchlist">
            {watchlist.data.items.map(item => <option value={item.id} key={item.id}>{item.name} · {item.region}</option>)}
          </optgroup> : null}
          {caseStudies.data?.map(study => <option value={study.area.id} key={study.area.id}>{study.area.name}</option>)}</select></label>
          <State {...areas}/>
          <ForestMap areas={areas.data?.items} watchlist={watchlist.data?.items} aoi={aoi} points={points} centerTarget={centerTarget}
            onArea={area => pickArea(area)}
            onPoint={drawing ? point => setPoints(current => current.length < 499 ? [...current, point] : current) : undefined}/>
          <div className="draw-controls">
            {drawing ? <>
              <span><MapPin size={16}/> {points.length} corners</span>
              <button type="button" className="button button-light button-small" disabled={!points.length} onClick={() => setPoints(current => current.slice(0, -1))}>Undo</button>
              <button type="button" className="button button-light button-small" onClick={() => { setDrawing(false); setPoints([]) }}>Cancel</button>
              <button type="button" className="button button-primary button-small" disabled={points.length < 3} onClick={() => { setGeometry(closePolygon(points)); custom() }}>Finish polygon</button>
            </> : <>
              <button type="button" className="button button-light button-small" onClick={() => { setDrawing(true); setPoints([]) }}><PencilLine size={16}/> Draw polygon</button>
              <label className="button button-light button-small upload-button"><FileUp size={16}/> Upload GeoJSON
                <input type="file" accept=".geojson,.json,application/geo+json,application/json" onChange={uploadGeoJson} hidden/>
              </label>
              {auth.user && areaText.trim() && <button type="button" className="button button-light button-small" disabled={watchSaving} onClick={saveToWatchlist}>
                <BookmarkPlus size={16}/> {watchSaving ? 'Saving…' : 'Save to Watchlist'}
              </button>}
            </>}
          </div>
          {watchSaved && <div className="watch-toast" role="status"><CheckCircle2 size={16}/> {watchSaved}</div>}
          <label>Coordinates or GeoJSON<textarea rows={4} placeholder={'74.82, 14.57\n74.96, 14.57\n74.96, 14.70\n74.82, 14.70'}
            value={areaText} onChange={event => { setAreaText(event.target.value); custom() }}/></label>
          <div className="draw-controls"><button type="button" className="button button-light button-small" onClick={applyArea}>Preview coordinates</button>
            <small>Longitude first. Maximum area 2,500 km².</small></div>
        </div>
      </Panel>
      <Panel title="Comparison settings" sub="Use the same season in different years to reduce seasonal differences.">
        <div className="panel-body form-stack">
          <label>Analysis name<input value={title} onChange={event => setTitle(event.target.value)} minLength={2} maxLength={120} placeholder="For example, Sirsi forest comparison" required/></label>
          <label>Region label<input value={region} onChange={event => setRegion(event.target.value)} minLength={2} maxLength={100} placeholder="Uttara Kannada" required/></label>
          <label>Baseline date<input type="date" min="2017-03-28" max={comparison || today()} value={baseline} onChange={event => setBaseline(event.target.value)} required/></label>
          <label>Comparison date<input type="date" min={baseline || '2017-03-28'} max={today()} value={comparison} onChange={event => setComparison(event.target.value)} required/></label>
          <button type="button" className="text-button" onClick={() => setShowAdvanced(current => !current)}>
            <SlidersHorizontal size={15}/> {showAdvanced ? 'Hide screening settings' : 'Screening thresholds and minimum patch area'}
          </button>
          {showAdvanced && <div className="advanced-box">
            <label>Minimum baseline NDVI ({baselineMin.toFixed(2)})
              <input type="number" min={0.10} max={0.85} step={0.05} value={baselineMin} onChange={e => setBaselineMin(Number(e.target.value) || 0.50)}/>
            </label>
            <label>Change threshold ΔNDVI ({threshold.toFixed(2)})
              <input type="number" min={0.05} max={0.60} step={0.05} value={threshold} onChange={e => setThreshold(Number(e.target.value) || 0.20)}/>
            </label>
            <label>Minimum connected patch (ha)
              <input type="number" min={0} max={100} step={0.01} required value={minimumPatch} onChange={e => setMinimumPatch(e.target.value)}/>
            </label>
            <p className="micro-copy">The default 0.5 ha filter removes small clusters of flagged pixels. Enter 0 to keep all connected patches.</p>
          </div>}
          <p className="micro-copy">Actual acquisitions can be up to 10 days from the requested dates. Forest screening uses the 2021 tree-cover reference when available.</p>
          <State error={error} />
          <State loading={auth.checking} error={auth.statusError || undefined} retry={auth.retry}/>
          {auth.user ? <button type="submit" className="button button-primary" disabled={pending || drawing}>
            {pending ? <LoaderCircle className="animate-spin" size={18}/> : <ScanLine size={18}/>}
            {pending ? 'Processing satellite bands…' : 'Run and save analysis'}</button>
            : <DataNote><p>Sign in to run and save your own analyses.</p><Link to={signIn} className="text-link">Sign in or create an account <ArrowRight size={16}/></Link></DataNote>}
          {pending && <p role="status" className="micro-copy">Loading Sentinel-2 imagery and screening for change · {elapsed}s</p>}
        </div>
      </Panel>
    </form>
    {result && <section className="result-section" id="analysis-results" tabIndex={-1}>
      <div className="section-heading"><div><p className="eyebrow">COMPARISON COMPLETE</p><h2>{result.title}</h2></div>
        <Badge mode={result.mode}/><Link className="button button-light" to={'/reports/' + result.id}>Open saved report <ArrowRight size={17}/></Link></div>
      <Result key={result.id} item={result} reviewToken={auth.token}/>
    </section>}
  </div>
}
