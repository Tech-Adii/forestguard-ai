import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Circle, CircleMarker, GeoJSON, ImageOverlay, MapContainer, Polygon, Polyline, Popup, ScaleControl, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import type { LatLngBoundsExpression, LatLngTuple, Map as LeafletMap } from 'leaflet'
import type { Polygon as GeoPolygon } from 'geojson'
import { Link } from 'react-router-dom'
import type { Alert, Analysis, AnalysisCard, Area, FireCluster, ReviewPatch, WatchlistItem } from '../types'
import { Badge } from './ui'
import { hotspotPolygon, number, stamp } from '../utils'

const REGION_VIEW: LatLngBoundsExpression = [[11.55, 73.35], [15.55, 77.15]]
const ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'

const positions = (polygon: GeoPolygon): LatLngTuple[][] =>
  polygon.coordinates.map(ring => ring.map(([lon, lat]) => [lat, lon]))
const latLngs = (points: [number, number][]): LatLngTuple[] => points.map(([lon, lat]) => [lat, lon])

function Fit({ bounds }: { bounds?: LatLngBoundsExpression }) {
  const map = useMap()
  useEffect(() => {
    if (bounds) map.fitBounds(bounds, { padding: [25, 25], maxZoom: 15 })
  }, [map, bounds])
  return null
}

function CenterJump({ target }: { target?: { lat: number; lon: number; zoom?: number; key: number } }) {
  const map = useMap()
  useEffect(() => {
    if (target) map.setView([target.lat, target.lon], target.zoom ?? 12, { animate: true })
  }, [map, target?.key])
  return null
}

function DrawClicks({ onPoint }: { onPoint?: (point: [number, number]) => void }) {
  useMapEvents({
    click: event => onPoint?.([Number(event.latlng.lng.toFixed(6)), Number(event.latlng.lat.toFixed(6))]),
  })
  return null
}

function ShareMap({ share }: { share?: (map: LeafletMap | null) => void }) {
  const map = useMap()
  useEffect(() => { share?.(map); return () => share?.(null) }, [map, share])
  return null
}

interface MapProps {
  shareMap?: (map: LeafletMap | null) => void
  areas?: Area[]
  watchlist?: WatchlistItem[]
  clusters?: FireCluster[]
  alerts?: Alert[]
  analyses?: AnalysisCard[]
  aoi?: GeoPolygon
  points?: [number, number][]
  onPoint?: (point: [number, number]) => void
  onArea?: (area: Area) => void
  onAlert?: (alert: Alert) => void
  overlay?: { url: string; bounds: LatLngBoundsExpression; opacity?: number }
  peakMarker?: { lat: number; lon: number; label: string }
  selectedPatch?: ReviewPatch
  centerTarget?: { lat: number; lon: number; zoom?: number; key: number }
  className?: string
  legend?: ReactNode
  label?: string
  disableZoomControls?: boolean
}

export function hotspotAnalyzeLink(lon: number, lat: number, title: string, region = 'Fire hotspot extent') {
  const poly = encodeURIComponent(JSON.stringify(hotspotPolygon(lon, lat)))
  return `/analyze?title=${encodeURIComponent(title)}&region=${encodeURIComponent(region)}&geometry=${poly}`
}

export function ForestMap({ areas = [], watchlist = [], clusters = [], alerts = [], analyses = [], aoi, points, onPoint, onArea, onAlert,
  overlay, peakMarker, selectedPatch, centerTarget, className = '', legend, label = 'Forest monitoring map', shareMap, disableZoomControls = false }: MapProps) {
  const [tilesMissing, setTilesMissing] = useState(false)
  const focus = useMemo<LatLngBoundsExpression | undefined>(() => {
    if (selectedPatch) {
      const geometry = selectedPatch.geometry
      const outerRings = geometry.type === 'Polygon' ? [geometry.coordinates[0]] : geometry.coordinates.map(polygon => polygon[0])
      return outerRings.flat().map(([lon, lat]) => [lat, lon] as LatLngTuple)
    }
    if (overlay) return overlay.bounds
    const outline = aoi && positions(aoi)[0]
    return outline?.length ? outline : undefined
  }, [overlay?.bounds, aoi, selectedPatch])
  const draft = points && latLngs(points)
  return <div className={'map-box ' + className} role="region" aria-label={label}>
    <MapContainer bounds={REGION_VIEW} scrollWheelZoom={false} doubleClickZoom={!onPoint}
      zoomControl={!disableZoomControls} attributionControl={!disableZoomControls} className={onPoint ? 'drawing-map' : ''}>
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" attribution={ATTRIBUTION} maxZoom={19}
        eventHandlers={{ loading: () => setTilesMissing(false), tileerror: () => setTilesMissing(true) }}/>
      {!disableZoomControls && <ScaleControl position="bottomleft" imperial={false}/>}
      <Fit bounds={focus}/>
      <CenterJump target={centerTarget}/>
      {shareMap && <ShareMap share={shareMap}/>}
      <DrawClicks onPoint={onPoint}/>
      {areas.map(area => <Polygon key={area.id} positions={positions(area.geometry)} bubblingMouseEvents={false} interactive={!onPoint}
        pathOptions={{ color: '#137858', weight: 2, fillColor: '#46a274', fillOpacity: .22 }}>
        {!onPoint && <Popup><strong>{area.name}</strong><br/>{area.region}<p>{area.description}</p>
          {onArea ? <button className="text-button" onClick={() => onArea(area)}>Select area</button>
            : <Link to={'/analyze?area=' + area.id}>Compare this area</Link>}</Popup>}
      </Polygon>)}
      {watchlist.map(item => <Polygon key={'watch-' + item.id} positions={positions(item.geometry)} bubblingMouseEvents={false} interactive={!onPoint}
        pathOptions={{ color: '#0f766e', weight: 2.5, dashArray: '6 4', fillColor: '#14b8a6', fillOpacity: .24 }}>
        {!onPoint && <Popup><strong>{item.name}</strong><br/>{item.category} · {item.region}
          <p>{item.notes || `${number(item.area_km2 * 100, 1)} ha monitored reserve.`}</p>
          <Link to={'/analyze?watchlist=' + item.id}>Analyze watchlist reserve</Link></Popup>}
      </Polygon>)}
      {analyses.map(analysis => <Polygon key={analysis.id} positions={positions(analysis.geometry)} bubblingMouseEvents={false}
        pathOptions={{ color: '#8668a5', weight: 3, dashArray: '5 5', fillOpacity: .22 }}>
        <Popup><strong>{analysis.title}</strong><p>{number(analysis.screening?.affected_ha ?? analysis.loss_km2 * 100, 2)} ha
          {analysis.screening?.kind === 'possible_tree_cover_loss' ? ' possible tree-cover loss.' : ' vegetation decrease.'}</p>
          <Badge mode={analysis.mode}/><p><Link to={'/reports/' + analysis.id}>Open report</Link></p></Popup>
      </Polygon>)}
      {overlay && <ImageOverlay url={overlay.url} bounds={overlay.bounds} opacity={overlay.opacity ?? 0.92}/>}
      {selectedPatch && <GeoJSON key={selectedPatch.id} data={selectedPatch.geometry}
        style={{ color: '#fff9e5', fill: false, weight: 3, dashArray: '5 4' }} interactive={false}/>}
      {peakMarker && <CircleMarker center={[peakMarker.lat, peakMarker.lon]} radius={7}
        pathOptions={{ color: '#fff', weight: 2.5, fillColor: '#dc2626', fillOpacity: 0.95 }}>
        <Popup><strong>Peak change location</strong><p>{peakMarker.label}</p></Popup>
      </CircleMarker>}
      {aoi && <Polygon positions={positions(aoi)} interactive={false}
        pathOptions={{ color: '#126248', dashArray: '6 5', weight: 2, fill: !overlay, fillOpacity: .24 }}/>}
      {draft && draft.length > 1 && <Polyline positions={draft} interactive={false} pathOptions={{ color: '#0c6249', dashArray: '5 5' }}/>}
      {draft?.map((point, index) => <CircleMarker key={index} center={point} radius={5} interactive={false} pathOptions={{ color: 'white', weight: 2, fillColor: '#0c6249', fillOpacity: 1 }}/>)}
      {clusters.map(cluster => <Circle key={cluster.id} center={[cluster.latitude, cluster.longitude]} radius={5000}
        bubblingMouseEvents={false} pathOptions={{ color: '#b42318', weight: 1.5, dashArray: '4 4', fillColor: '#ef4444', fillOpacity: .14 }}>
        <Popup><strong>Active fire cluster ({cluster.count} detections)</strong>
          <p>Nearest: {cluster.nearest_area} ({number(cluster.nearest_distance_km, 1)} km)</p>
          {cluster.max_frp_mw != null && <p>Peak FRP: {cluster.max_frp_mw.toFixed(1)} MW</p>}
          <p><Link to={hotspotAnalyzeLink(cluster.longitude, cluster.latitude, `Fire impact · ${cluster.nearest_area}`, cluster.nearest_area)}>Analyze burn around cluster</Link></p></Popup>
      </Circle>)}
      {alerts.map(alert => <CircleMarker key={alert.id} center={[alert.latitude, alert.longitude]} radius={7}
        bubblingMouseEvents={false} pathOptions={{ color: '#fffbed', weight: 2, fillColor: alert.type === 'fire' ? '#bf5d24' : '#81599f', fillOpacity: .95 }}>
        <Popup><strong>{alert.title}</strong><p>{alert.region} · {stamp(alert.timestamp)}</p><Badge mode={alert.mode}/>
          {onAlert && <p><button className="text-button" onClick={() => onAlert(alert)}>View details</button></p>}
          {alert.type === 'fire' && <p><Link to={hotspotAnalyzeLink(alert.longitude, alert.latitude, `Hotspot impact · ${alert.region}`, alert.region)}>Analyze impact around hotspot</Link></p>}</Popup>
      </CircleMarker>)}
    </MapContainer>
    {tilesMissing && <div className="tile-note" role="status">Some OpenStreetMap tiles are unavailable. Overlays remain interactive.</div>}
    {legend && <div className="map-legend">{legend}</div>}
  </div>
}

export function Legend({ fires = true, analyses = false, areas = true, watchlist = false, clusters = false }: {
  fires?: boolean; analyses?: boolean; areas?: boolean; watchlist?: boolean; clusters?: boolean
}) {
  return <>
    {areas && <span><i className="legend-area"/>Study boundary</span>}
    {watchlist && <span><i className="legend-watchlist"/>My watchlist</span>}
    {analyses && <span><i className="legend-analysis"/>Analysis</span>}
    {clusters && <span><i className="legend-cluster"/>5 km fire cluster</span>}
    {fires && <span><i className="legend-fire"/>Fire detection</span>}
  </>
}

type LayerKey = 'true-color' | 'ndvi' | 'change' | 'recovery' | 'burn' | 'moisture'

export function ComparisonMaps({ analysis, selectedPatch }: { analysis: Analysis; selectedPatch?: ReviewPatch }) {
  const [layer, setLayer] = useState<LayerKey>('change')
  const [viewMode, setViewMode] = useState<'split' | 'swipe'>('split')
  const [swipePercent, setSwipePercent] = useState(50)
  const [opacity, setOpacity] = useState(0.92)
  const [before, setBefore] = useState<LeafletMap | null>(null)
  const [after, setAfter] = useState<LeafletMap | null>(null)
  const syncing = useRef(false)
  const [west, south, east, north] = analysis.bounds
  const bounds = useMemo<LatLngBoundsExpression>(() => [[south, west], [north, east]], [south, west, east, north])
  const peak = !analysis.screening && analysis.patch_stats?.peak_lat != null && analysis.patch_stats?.peak_lon != null
    ? { lat: analysis.patch_stats.peak_lat, lon: analysis.patch_stats.peak_lon,
        label: `${analysis.patch_stats.peak_lat.toFixed(4)}, ${analysis.patch_stats.peak_lon.toFixed(4)}` }
    : undefined

  useEffect(() => {
    if (!before || !after) return
    function sync(source: LeafletMap, target: LeafletMap) {
      if (syncing.current || !source.getPane('mapPane') || !target.getPane('mapPane')) return
      if (target.getZoom() === source.getZoom() && target.getCenter().equals(source.getCenter(), 1e-7)) return
      syncing.current = true
      try { target.setView(source.getCenter(), source.getZoom(), { animate: false }) }
      finally { syncing.current = false }
    }
    const syncAfter = () => sync(before, after)
    const syncBefore = () => sync(after, before)
    before.on('move', syncAfter)
    before.on('moveend', syncAfter)
    after.on('move', syncBefore)
    after.on('moveend', syncBefore)
    syncAfter()
    return () => {
      before.off('move', syncAfter); before.off('moveend', syncAfter)
      after.off('move', syncBefore); after.off('moveend', syncBefore)
    }
  }, [before, after])

  const layerOptions: { key: LayerKey; label: string; url: string; caption: string; title: string }[] = [
    { key: 'change', label: 'Loss highlight', url: analysis.screening_image || analysis.change_image, title: 'Comparison and flagged change',
      caption: analysis.screening_image ?
        'Amber marks change patches that met the screening rules. Gray marks pixels excluded from comparison.' :
        'Amber marks detected vegetation decrease.' },
    { key: 'ndvi', label: 'NDVI greenness', url: analysis.after_image, title: 'Comparison NDVI',
      caption: 'Green indicates denser vegetation (higher NDVI). Gray marks clouds, shadows, or masked pixels.' },
  ]
  if (analysis.after_rgb && analysis.before_rgb) {
    layerOptions.push({
      key: 'true-color', label: 'Natural color', url: analysis.after_rgb, title: 'Comparison imagery',
      caption: 'Red, green, and blue reflectance from the two acquisitions. Clouds and shadows may still appear in this view.',
    })
  }
  if (analysis.recovery_image) {
    layerOptions.push({
      key: 'recovery', label: 'Greening', url: analysis.recovery_image, title: 'Detected greening',
      caption: 'Bright green highlights areas where NDVI increased by at least ' + analysis.threshold.toFixed(2) + '.',
    })
  }
  if (analysis.burn_image) {
    layerOptions.push({
      key: 'burn', label: 'Burn severity (dNBR)', url: analysis.burn_image, title: 'Burn severity (dNBR)',
      caption: 'Yellow to dark crimson highlights increasing dNBR burn severity (Low ≥ 0.10 to High ≥ 0.66).',
    })
  }
  if (analysis.moisture_image) {
    layerOptions.push({
      key: 'moisture', label: 'Canopy moisture (NDMI)', url: analysis.moisture_image, title: 'Comparison moisture (NDMI)',
      caption: 'Teal-blue indicates higher canopy water content; brown-amber indicates drier or moisture-stressed vegetation.',
    })
  }
  const activeLayer = layerOptions.find(item => item.key === layer) || layerOptions[0]
  const naturalColor = activeLayer.key === 'true-color' && analysis.before_rgb
  const beforeImage = naturalColor || analysis.before_image
  const baselineLabel = naturalColor ? 'Baseline imagery' : 'Baseline NDVI'

  return <div className="comparison">
    <div className="comparison-head">
      <div className="layer-pills" role="group" aria-label="Spectral layer">
        {layerOptions.map(option => <button type="button" key={option.key}
          className={'pill-button ' + (activeLayer.key === option.key ? 'is-active' : '')}
          aria-pressed={activeLayer.key === option.key} onClick={() => setLayer(option.key)}>{option.label}</button>)}
      </div>
      <div className="comparison-tools">
        <label className="opacity-control">Overlay {Math.round(opacity * 100)}%
          <input type="range" min={30} max={100} value={Math.round(opacity * 100)}
            onChange={e => setOpacity(Number(e.target.value) / 100)} aria-label="Satellite overlay opacity"/>
        </label>
        <div className="layer-pills" role="group" aria-label="Comparison view mode">
          <button type="button" className={'pill-button ' + (viewMode === 'split' ? 'is-active' : '')} onClick={() => setViewMode('split')}>Side-by-side</button>
          <button type="button" className={'pill-button ' + (viewMode === 'swipe' ? 'is-active' : '')} onClick={() => setViewMode('swipe')}>Swipe slider</button>
        </div>
      </div>
    </div>
    <p className="micro-copy comparison-note">{activeLayer.caption} Lower overlay opacity to see roads, rivers, and villages underneath.</p>
    {viewMode === 'split' ? <div className="compare-grid">
      <div><h3>{baselineLabel}</h3><ForestMap shareMap={setBefore} selectedPatch={selectedPatch} aoi={analysis.geometry} overlay={{ url: beforeImage, bounds, opacity }} label={baselineLabel + ' map'}/></div>
      <div><h3>{activeLayer.title}</h3><ForestMap aoi={analysis.geometry} peakMarker={peak} selectedPatch={selectedPatch}
        shareMap={setAfter} overlay={{ url: activeLayer.url, bounds, opacity }} label={activeLayer.title + ' map'}/></div>
    </div> : <div className="swipe-wrapper">
      <div className="swipe-labels"><span>{baselineLabel}</span><span>{activeLayer.title}</span></div>
      <div className="swipe-stage">
        <ForestMap shareMap={setBefore} aoi={analysis.geometry} selectedPatch={selectedPatch} overlay={{ url: beforeImage, bounds, opacity }} label="Swipe baseline map"/>
        <div className="swipe-overlay" style={{ clipPath: `inset(0 0 0 ${swipePercent}%)` }} aria-hidden="true">
          <ForestMap shareMap={setAfter} aoi={analysis.geometry} peakMarker={peak} selectedPatch={selectedPatch} overlay={{ url: activeLayer.url, bounds, opacity }} disableZoomControls/>
        </div>
        <div className="swipe-divider" style={{ left: `${swipePercent}%` }} aria-hidden="true"/>
        <input className="swipe-range" type="range" min={5} max={95} value={swipePercent}
          onChange={event => setSwipePercent(Number(event.target.value))} aria-label="Swipe between baseline and comparison layers"/>
      </div>
    </div>}
  </div>
}
