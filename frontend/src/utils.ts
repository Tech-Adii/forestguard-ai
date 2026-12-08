import type { Polygon } from 'geojson'
import type { Mode } from './types'

export const regions = [
  'Uttara Kannada', 'Shivamogga', 'Kodagu', 'Chamarajanagar', 'Kodagu & Mysuru',
  'Chikkamagaluru', 'Western Ghats region', 'Maui, Hawaiʻi', 'Custom area',
]

export function hotspotPolygon(longitude: number, latitude: number, pad = 0.03): Polygon {
  const clampLon = (v: number) => Math.max(-179.9, Math.min(179.9, Number(v.toFixed(5))))
  const clampLat = (v: number) => Math.max(-79.9, Math.min(83.9, Number(v.toFixed(5))))
  const w = clampLon(longitude - pad), e = clampLon(longitude + pad)
  const s = clampLat(latitude - pad), n = clampLat(latitude + pad)
  return { type: 'Polygon', coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]] }
}
export const number = (value: number, digits = 1) => Intl.NumberFormat('en-IN', { maximumFractionDigits: digits }).format(value)
export const day = (value: string) => new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
}).format(new Date(value))
export const stamp = (value: string) => new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'UTC',
}).format(new Date(value)) + ' UTC'

export const modeLabel = (mode: Mode) => mode === 'archive' ? 'Archived imagery' : 'Satellite data'
export const today = () => new Date().toISOString().slice(0, 10)
export function daysAgo(days: number) {
  return new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10)
}

export function closePolygon(points: [number, number][]): Polygon {
  return { type: 'Polygon', coordinates: [[...points, points[0]]] }
}

export function parseArea(value: string): Polygon {
  const trimmed = value.trim()
  if (!trimmed) throw new Error('Draw an area, select a study area, or enter coordinates.')
  let polygon: Polygon
  if (trimmed.startsWith('{')) {
    const parsed = JSON.parse(trimmed)
    polygon = parsed.type === 'Feature' ? parsed.geometry : parsed
  } else {
    const points = trimmed.split(/\r?\n/).filter(line => line.trim()).map(line => {
      const slots = line.trim().split(/[\s,]+/)
      if (slots.length !== 2 || slots.some(slot => !slot)) throw new Error('Enter one longitude, latitude pair per line.')
      return slots.map(Number) as [number, number]
    })
    if (points.length < 3) throw new Error('Enter at least three corners.')
    const last = points[points.length - 1]
    polygon = last[0] === points[0][0] && last[1] === points[0][1]
      ? { type: 'Polygon', coordinates: [points] } : closePolygon(points)
  }
  if (polygon?.type !== 'Polygon' || !Array.isArray(polygon.coordinates) || !polygon.coordinates.length || polygon.coordinates.length > 12)
    throw new Error('Provide a GeoJSON Polygon or Polygon Feature with up to 12 rings.')
  for (const ring of polygon.coordinates) {
    if (!Array.isArray(ring) || ring.length < 4 || ring.length > 500) throw new Error('Each ring must contain 4–500 positions.')
    if (ring.some(point => !Array.isArray(point) || point.length !== 2 || !point.every(Number.isFinite)
      || Math.abs(point[0]) > 180 || point[1] < -80 || point[1] > 84))
      throw new Error('Use longitude from −180 to 180 and latitude from −80 to 84.')
    const first = ring[0], last = ring[ring.length - 1]
    if (first[0] !== last[0] || first[1] !== last[1]) throw new Error('Close each GeoJSON ring by repeating its first position.')
  }
  return { type: 'Polygon', coordinates: polygon.coordinates }
}
