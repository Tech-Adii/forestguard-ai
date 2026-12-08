import '@testing-library/jest-dom/vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { UseCases } from '../pages/usecases'
import { Result } from './result'
import type { Analysis } from '../types'
import { FeedBadge, FilterBar, State } from './ui'

vi.mock('./maps', () => ({
  ComparisonMaps: () => <div data-testid="mock-comparison-maps">Mock maps</div>,
}))

if (!globalThis.ResizeObserver) {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
}

afterEach(cleanup)

describe('monitoring controls', () => {
  it('applies a selected alert type and clears active filters', () => {
    const change = vi.fn()
    render(<FilterBar filters={{ region: 'Kodagu' }} onChange={change} include={['region', 'type']}/>)
    fireEvent.change(screen.getByLabelText('Alert type'), { target: { value: 'fire' } })
    expect(change).toHaveBeenLastCalledWith({ region: 'Kodagu', type: 'fire' })
    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
    expect(change).toHaveBeenLastCalledWith({})
  })

  it('labels stale observations and supports retry after a feed error', () => {
    const retry = vi.fn()
    render(<><FeedBadge status="stale"/><State error="Feed unavailable" retry={retry}/></>)
    expect(screen.getByText('Last download')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Feed unavailable')
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(retry).toHaveBeenCalledOnce()
  })

  it('renders and filters all 10 real-world ForestGuard use cases', () => {
    render(<MemoryRouter><UseCases/></MemoryRouter>)
    expect(screen.getAllByText(/Use case #/)).toHaveLength(10)
    fireEvent.click(screen.getByRole('tab', { name: 'Fire & Disaster' }))
    expect(screen.getAllByText(/Use case #/)).toHaveLength(3)
  })

  it('renders plain-English summary, fire context, and recommendations inside analysis report', () => {
    const sample: Analysis = {
      id: 'a-1', title: 'Sirsi study', region: 'Uttara Kannada', created_at: '2026-12-08T10:00:00Z',
      baseline_date: '2023-08-03', comparison_date: '2023-08-13',
      geometry: { type: 'Polygon', coordinates: [[[74.82, 14.57], [74.9, 14.57], [74.9, 14.65], [74.82, 14.65], [74.82, 14.57]]] },
      mode: 'live', source: 'Element 84 Earth Search', area_km2: 1.5, loss_km2: 0.2, loss_percent: 13.3,
      gain_km2: 0.05, gain_percent: 3.3, net_change_km2: -0.15, note: null, method: 'Sentinel-2 screening',
      threshold: 0.2, baseline_min_ndvi: 0.5, baseline_ndvi: 0.72, comparison_ndvi: 0.51, coverage_percent: 94.0,
      confidence: 'High clear-pixel coverage', resolution_m: 10, limitations: ['Requires field verification.'],
      baseline_scene: { id: 'S2A-1', acquired_at: '2023-08-03T05:00:00Z', cloud_percent: 4 },
      comparison_scene: { id: 'S2A-2', acquired_at: '2023-08-13T05:00:00Z', cloud_percent: 8 },
      bounds: [74.82, 14.57, 74.9, 14.65],
      before_image: 'data:image/png;base64,AA==', after_image: 'data:image/png;base64,AA==', change_image: 'data:image/png;base64,AA==',
      plain_summary: { headline: 'Noticeable canopy decline across 20.0 hectares.', story: 'Clear satellite view.', bullets: ['Bullet one'] },
      health_score: { score: 68, grade: 'Moderate impact' },
      patch_stats: { patch_count: 2, largest_patch_ha: 14.5, pattern: 'Mixed cluster', peak_lat: 14.61, peak_lon: 74.86 },
      fire_context: { status: 'current', fires_inside: 0, fires_within_10km: 1, fires_within_25km: 2, summary: 'Elevated fire alert: 1 hotspot within 10 km.' },
      recommendations: ['Verify peak spot in the field.'],
    }
    render(<Result item={sample}/>)
    expect(screen.getByText('Noticeable canopy decline across 20.0 hectares.')).toBeInTheDocument()
    expect(screen.getByText('68')).toBeInTheDocument()
    expect(screen.getByText('Elevated fire alert: 1 hotspot within 10 km.')).toBeInTheDocument()
    expect(screen.getByText('Verify peak spot in the field.')).toBeInTheDocument()
    expect(screen.getByText(/Quick guide: how to read these numbers/)).toBeInTheDocument()
  })
})
