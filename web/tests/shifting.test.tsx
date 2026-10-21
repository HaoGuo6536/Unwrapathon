import { readFileSync } from 'node:fs'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen, within } from '@testing-library/react'
import type { RunArtifact } from '../src/api/types'
import { shiftingText } from '../src/api/drift'
import { ThemeDetail } from '../src/pages/ThemeDetail'

const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
const detail = () => ({ ...structuredClone(run.themes[0]), children: [] })
function serve(value: ReturnType<typeof detail>) {
  vi.stubGlobal('fetch', vi.fn(async (url) => {
    const path = String(url)
    const id = path.split('/').at(-1)!
    return new Response(JSON.stringify(path.startsWith('/api/records/')
      ? { record_id: id, ...run.records[id] } : value), { status: 200 })
  }))
}
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

describe('Why Shifting detail evidence', () => {
  it('shows the generated fixture quote and provenance separately from verified citations', async () => {
    const value = detail()
    serve(value)
    render(<ThemeDetail id={value.theme_id} meta={run.meta} />)
    const section = await screen.findByRole('region', { name: 'Why Shifting' })
    // The fixture's readout bucket 1 on a daily grid from origin 0 is 1970-01-02.
    expect(screen.getByText('Shifting · as of 1970-01-02')).toBeTruthy()
    expect(section.textContent).toContain('Shifting · as of 1970-01-02. Synthetic-calibrated')
    expect(within(section).getByRole('heading', { name: 'Why Shifting' })).toBeTruthy()
    expect(section.querySelector('blockquote')?.textContent).toBe(value.drift!.quotes![0].quote)
    expect(section.textContent).toContain(value.drift!.quotes![0].record_id)
    expect(section.textContent).toContain('Block: b1')
    expect(section.textContent).toContain('Synthetic-calibrated threshold')
    expect(section.textContent).not.toContain('✓')
  })
  it('names the readout date only when the grid is known', () => {
    const drift = detail().drift
    expect(shiftingText(drift, run.meta)).toBe('Shifting · as of 1970-01-02')
    expect(shiftingText(drift, null)).toBe('Shifting')
    expect(shiftingText(drift, { ...run.meta, bucket_seconds: null })).toBe('Shifting')
    expect(shiftingText({ ...drift!, bucket: undefined }, run.meta)).toBe('Shifting')
  })
  it('renders HTML, Markdown and line breaks as literal text only', async () => {
    const value = detail()
    const quote = '<script>alert(1)</script> **literal** [click](javascript:alert(1))\nNext line.'
    value.drift!.quotes![0].quote = quote
    serve(value)
    render(<ThemeDetail id={value.theme_id} meta={run.meta} />)
    const section = await screen.findByRole('region', { name: 'Why Shifting' })
    expect(section.querySelector('blockquote')?.textContent).toBe(quote)
    expect(section.querySelector('script, a, strong')).toBeNull()
  })
  it.each(['absent', 'null', 'quiet', 'empty'] as const)('hides explanation when drift is %s', async (mode) => {
    const value = detail()
    if (mode === 'absent') delete value.drift
    if (mode === 'null') value.drift = null
    if (mode === 'quiet') value.drift!.shifting = false
    if (mode === 'empty') value.drift!.quotes = []
    serve(value)
    render(<ThemeDetail id={value.theme_id} meta={run.meta} />)
    await screen.findByText('No child themes.')
    expect(screen.queryByRole('heading', { name: 'Why Shifting' })).toBeNull()
  })
})
