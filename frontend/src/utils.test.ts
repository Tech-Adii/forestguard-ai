import { describe, expect, it } from 'vitest'
import { hotspotPolygon, modeLabel, parseArea } from './utils'

describe('area input', () => {
  it('preserves GeoJSON coordinate order and closes a typed ring', () => {
    const polygon = parseArea('74.82, 14.57\n74.96, 14.57\n74.96, 14.70')
    expect(polygon.coordinates[0]).toEqual([[74.82, 14.57], [74.96, 14.57], [74.96, 14.70], [74.82, 14.57]])
  })

  it('rejects out-of-range coordinates and open GeoJSON rings', () => {
    expect(() => parseArea('181, 14\n74, 14\n74, 15')).toThrow(/longitude/)
    expect(() => parseArea(JSON.stringify({
      type: 'Polygon', coordinates: [[[74, 14], [75, 14], [75, 15], [74, 15]]],
    }))).toThrow(/Close each/)
  })

  it('labels recorded observations as satellite data', () => {
    expect(modeLabel('live')).toBe('Satellite data')
  })

  it('builds a closed GeoJSON bounding box around a thermal hotspot', () => {
    const box = hotspotPolygon(75.5, 13.2, 0.03)
    expect(box.type).toBe('Polygon')
    expect(box.coordinates[0]).toHaveLength(5)
    expect(box.coordinates[0][0]).toEqual(box.coordinates[0][4])
  })
})
