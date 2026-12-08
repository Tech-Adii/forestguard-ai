import { CalendarDays, Crosshair, Layers3, MapPinned, ScanLine, Trees } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { api, useApi } from '../api'
import type { Analysis, PatchReview, ReviewPatch, ReviewStatus, Scene } from '../types'
import { day, number } from '../utils'
import { ComparisonMaps } from './maps'
import { Badge, DataNote, Panel, State } from './ui'

const REVIEW_LABELS: Record<ReviewStatus, string> = {
  needs_verification: 'Needs verification',
  change_observed: 'Change observed',
  dismissed: 'Dismissed',
}

function Acquisition({ scene, requested, label }: { scene: Scene; requested: string; label: string }) {
  return <div className="scene"><CalendarDays size={19} aria-hidden/><div>
    <strong>{label} · {day(scene.acquired_at)}</strong>
    <small>Requested {day(requested)} · {scene.cloud_percent == null ? 'Tile cloud cover unavailable' : number(scene.cloud_percent) + '% tile cloud cover'}</small>
    <code>{scene.id}</code>
  </div></div>
}

function ReviewForm({ patch, value, analysisId, reviewToken, onSave }: {
  patch: ReviewPatch; value?: PatchReview; analysisId: string; reviewToken: string; onSave: (review: PatchReview) => void
}) {
  const [status, setStatus] = useState<ReviewStatus>(value?.status ?? 'needs_verification')
  const [notes, setNotes] = useState(value?.notes ?? '')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setSaved(false)
    setError('')
    try {
      const review = await api<PatchReview>('/analyses/' + analysisId + '/reviews/' + patch.id, reviewToken, {
        method: 'PUT',
        body: JSON.stringify({ status, notes }),
      })
      onSave(review)
      setSaved(true)
    } catch (failure) {
      setError((failure as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return <form className="form-stack patch-form" onSubmit={submit}>
    <label>Review status<select value={status} disabled={saving}
      onChange={event => { setSaved(false); setStatus(event.target.value as ReviewStatus) }}>
      {Object.entries(REVIEW_LABELS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select></label>
    <label>Evidence notes<textarea rows={3} maxLength={500} value={notes} disabled={saving}
      placeholder="Record the image date, field visit or reason for dismissal."
      onChange={event => { setSaved(false); setNotes(event.target.value) }}/></label>
    <div className="draw-controls">
      <button className="button button-primary button-small" disabled={saving}>{saving ? 'Saving…' : 'Save review'}</button>
      {saved && <span role="status">Review saved</span>}
    </div>
    <State error={error}/>
  </form>
}

function PatchInspector({ item, selected, reviewToken, onSelect }: {
  item: Analysis; selected?: ReviewPatch; reviewToken?: string | null; onSelect: (patch?: ReviewPatch) => void
}) {
  const [saved, setSaved] = useState<Record<number, PatchReview>>({})
  const patches = item.review_patches ?? []
  const available = item.mode === 'live' && !!reviewToken && patches.length > 0
  const reviews = useApi<PatchReview[]>(available ? '/analyses/' + item.id + '/reviews' : null, reviewToken)
  const lookup: Partial<Record<number, PatchReview>> = {
    ...Object.fromEntries((reviews.data ?? []).map(review => [review.patch_id, review])),
    ...saved,
  }
  if (!item.screening) return null
  return <Panel title="Review mapped patches" className="patch-inspector"
    sub={patches.length > 0 ? 'Showing ' + patches.length + ' of ' + item.screening.patch_count + ' patches, ranked by area.' : undefined}>
    {patches.length === 0 ? <State empty="No patches met the current screening rules."/> : <div className="panel-body patch-grid">
      <div className="patch-list" role="group" aria-label="Ranked patches">
        {patches.map(patch => {
          const review = lookup[patch.id]
          return <button type="button" key={patch.id} className="patch-row" aria-pressed={selected?.id === patch.id}
            onClick={() => onSelect(patch)}>
            <span className="patch-number">{patch.id}</span><span><strong>{number(patch.area_ha, 2)} ha</strong>
              <small>{review ? REVIEW_LABELS[review.status] : 'Awaiting review'}</small></span>
            <Crosshair size={17} aria-hidden/>
          </button>
        })}
      </div>
      <div className="patch-details">
        {selected ? <>
          <div className="draw-controls"><h3>Patch {selected.id}</h3><button type="button" className="text-button" onClick={() => onSelect()}>Clear selection</button></div>
          <dl className="evidence-values">
            <div><dt>Affected area</dt><dd>{number(selected.area_ha, 2)} ha</dd></div>
            <div><dt>Mean NDVI drop</dt><dd>{selected.mean_ndvi_drop.toFixed(3)}</dd></div>
            <div><dt>Point inside patch</dt><dd>{selected.latitude.toFixed(5)}, {selected.longitude.toFixed(5)}</dd></div>
          </dl>
          <a className="text-link" href="#comparison-evidence">View highlighted patch on map <Crosshair size={15}/></a>
          <State {...reviews}/>
          {available && reviewToken && reviews.data && <ReviewForm key={selected.id} patch={selected} analysisId={item.id} reviewToken={reviewToken}
            value={lookup[selected.id]} onSave={review => setSaved(current => ({ ...current, [review.patch_id]: review }))}/>}
        </> : <p className="micro-copy">Select a patch to inspect its area, NDVI drop, and location.</p>}
      </div>
    </div>}
  </Panel>
}

export function Result({ item, reviewToken }: { item: Analysis; reviewToken?: string | null }) {
  const [selected, setSelected] = useState<ReviewPatch>()
  const screening = item.screening
  const tree = screening?.kind === 'possible_tree_cover_loss'
  const affected = screening?.affected_ha ?? item.loss_km2 * 100
  const percent = screening ? screening.affected_percent : item.loss_percent
  const title = tree ? 'Possible tree-cover loss' : 'Vegetation decrease'
  const metrics = [
    { title, value: number(affected, 2) + ' ha', Icon: ScanLine, tone: 'amber',
      sub: percent == null ? 'No observable baseline canopy' : number(percent, 2) + '% of ' + (tree ? 'observed baseline canopy' : 'clear overlap') },
    { title: 'Clear overlap', value: number(item.coverage_percent, 1) + '%', Icon: Layers3, tone: 'teal',
      sub: screening ? number(screening.observed_ha, 2) + ' ha measured on both dates' : item.confidence },
    { title: tree ? 'Canopy above threshold' : 'Study area', Icon: Trees, tone: 'green',
      value: tree ? number(screening.baseline_canopy_ha ?? 0, 1) + ' → ' + number(screening.comparison_canopy_ha ?? 0, 1) + ' ha' : number(item.area_km2 * 100, 2) + ' ha',
      sub: tree ? 'Baseline → comparison on the same pixels' : 'Area of the study boundary' },
    { title: 'Flagged patches', value: number(screening?.patch_count ?? item.patch_stats?.patch_count ?? 0, 0), Icon: MapPinned, tone: 'moss',
      sub: screening ? 'Minimum patch area ' + number(screening.minimum_patch_ha, 2) + ' ha' : 'Edge-connected change pixels' },
  ]
  return <div className="result-stack">
    {item.note && <DataNote>{item.note}</DataNote>}
    {screening?.reference_note && <DataNote>{screening.reference_note} The report uses the broader vegetation screen.</DataNote>}
    <div className="metric-grid metric-grid-auto">{metrics.map(({ title: label, value, sub, Icon, tone }) => <article className="panel metric" key={label}>
      <div className="metric-label"><span className={'metric-icon ' + tone}><Icon size={19}/></span><span>{label}</span></div>
      <strong>{value}</strong><p>{sub}</p>
    </article>)}</div>
    {item.coverage_percent < 50 && <DataNote>Less than half of the study area was visible on both dates. Check a different scene pair before drawing conclusions about the full boundary.</DataNote>}
    {tree && screening.tree_overlap_percent != null && screening.tree_overlap_percent < 50 &&
      <DataNote>Less than half of the reference tree cover was visible on both dates. Additional acquisitions can fill these gaps.</DataNote>}

    <div id="comparison-evidence" tabIndex={-1}>
      <Panel title="Satellite comparison" sub={item.source} action={<Badge mode={item.mode}/>}>
        <div className="panel-body evidence-body">
          <div className="compare-grid scene-grid">
            <Acquisition scene={item.baseline_scene} requested={item.baseline_date} label="Baseline"/>
            <Acquisition scene={item.comparison_scene} requested={item.comparison_date} label="Comparison"/>
          </div>
          <ComparisonMaps analysis={item} selectedPatch={selected}/>
          <div className="print-evidence">
            <figure><img src={item.before_image} alt="Baseline greenness"/><figcaption>Baseline NDVI</figcaption></figure>
            <figure><img src={item.screening_image || item.change_image} alt="Satellite change overlay"/><figcaption>Amber indicates flagged change</figcaption></figure>
          </div>
        </div>
      </Panel>
    </div>
    {screening && <PatchInspector item={item} selected={selected} reviewToken={reviewToken} onSelect={setSelected}/>}
    {!screening && item.plain_summary && <Panel title="Original report summary">
      <div className="panel-body prose-block"><h3>{item.plain_summary.headline}</h3><p>{item.plain_summary.story}</p>
        {item.health_score && <p>Original canopy score <strong>{item.health_score.score}</strong>/100</p>}
        {item.recommendations?.length ? <ul>{item.recommendations.map(step => <li key={step}>{step}</li>)}</ul> : null}
      </div>
    </Panel>}

    <div className="report-grid">
      <Panel title="How the area was calculated">
        <div className="panel-body prose-block">
          <p><strong>{item.method}</strong></p>
          <p>Each flagged pixel started at NDVI ≥ {item.baseline_min_ndvi.toFixed(2)} and dropped by at least {item.threshold.toFixed(2)}.
            {tree && ' It also fell below the baseline threshold and overlapped the 2021 reference tree-cover class.'}</p>
          <p>The analysis adds the areas of qualifying cells at an effective resolution of {number(item.resolution_m, 1)} m.
            {screening && ' Cells sharing a side form a patch. Patches below the minimum area are excluded from the reported total.'}</p>
          {screening && <dl className="evidence-values">
            <div><dt>Raster study footprint</dt><dd>{number(screening.grid_area_ha, 2)} ha</dd></div>
            <div><dt>Area unobserved on either date</dt><dd>{number(Math.max(0, screening.grid_area_ha - screening.observed_ha), 2)} ha</dd></div>
            <div><dt>Area below minimum patch size</dt><dd>{number(Math.max(0, screening.candidate_ha - screening.affected_ha), 2)} ha</dd></div>
            {tree && <>
              <div><dt>Tree-cover reference mapped</dt><dd>{number(screening.reference_coverage_percent ?? 0, 1)}% of grid</dd></div>
              <div><dt>Reference trees visible both dates</dt><dd>{number(screening.observed_tree_ha ?? 0, 2)} of {number(screening.reference_tree_ha ?? 0, 2)} ha</dd></div>
            </>}
            <div><dt>All pixels with vegetation decrease</dt><dd>{number(item.loss_km2 * 100, 2)} ha</dd></div>
          </dl>}
          {tree && <p><a className="text-link" href="https://esa-worldcover.org/en/data-access">ESA WorldCover 2021 v200 · class 10</a></p>}
        </div>
      </Panel>
      <Panel title="Interpretation and verification">
        <div className="panel-body prose-block">
          <p>Two satellite observations provide candidates for follow-up. Check flagged patches using a third date, higher-resolution imagery, or documented field observations.</p>
          <ul>{item.limitations.map(line => <li key={line}>{line}</li>)}</ul>
          {item.case_reference_url && <p>The case study covers a selected area and acquisition pair. The regional study provides independent context for deforestation in Guacamayo. <a className="text-link" href={item.case_reference_url}>MAAP regional study</a></p>}
        </div>
      </Panel>
    </div>
    {!screening && <Panel title="Quick guide: how to read these numbers">
      <div className="panel-body prose-block"><p>NDVI shows vegetation greenness. The clear overlap measures the area represented on both dates.</p></div>
    </Panel>}
    <Panel title="Supporting spectral observations">
      <div className="panel-body">
        <dl className="evidence-values spectral-summary">
          <div><dt>Mean NDVI</dt><dd>{item.baseline_ndvi.toFixed(3)} → {item.comparison_ndvi.toFixed(3)}</dd></div>
          <div><dt>Greening signal</dt><dd>{number((item.gain_km2 ?? 0) * 100, 2)} ha</dd></div>
          {item.burn_affected_km2 != null && <div><dt>Burn-related signal (dNBR ≥ 0.27)</dt><dd>{number(item.burn_affected_km2 * 100, 2)} ha</dd></div>}
          {item.moisture_stress_km2 != null && <div><dt>Moisture-index decrease</dt><dd>{number(item.moisture_stress_km2 * 100, 2)} ha</dd></div>}
        </dl>
        {item.fire_context && <p className="micro-copy">Recent NASA FIRMS context · <span>{item.fire_context.summary || item.fire_context.note}</span></p>}
      </div>
    </Panel>
  </div>
}
