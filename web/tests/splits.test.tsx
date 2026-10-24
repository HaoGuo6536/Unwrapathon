import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { configureDataset } from '../src/api/client'
import { Splits } from '../src/pages/Splits'
import type { SplitComparison } from '../src/api/types'

const text = 'Great story 😀 that hooked me for weeks, but the servers crash every single night for me.'
const cut = Array.from(text).indexOf('b')  // A code-point offset, as the API sends it.
const comparison = (view: string): SplitComparison => ({
  dataset_segmenter: 'rules', view,
  summary: { reviews: 10, reviews_with_topic_cuts: 1, topic_cuts: 1, cuts_by_cue: { but: 1 },
    reviews_split_differently: 1, blocks_length: 10, blocks_rules: 11, sample_size: 1 },
  reviews: [{ record_id: 'abcdef12-0000', text, length_cuts: [], rule_cuts: [cut],
    topic_cuts: [{ offset: cut, cue: 'but' }], sample: true }],
})
const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => {
  localStorage.clear(); configureDataset('bg3_rules'); vi.stubGlobal('fetch', fetchMock)
  fetchMock.mockImplementation(async (url) => new Response(JSON.stringify(comparison(new URL(String(url), 'http://x').searchParams.get('view')!))))
})
afterEach(() => { cleanup(); configureDataset(null); vi.unstubAllGlobals(); fetchMock.mockReset() })

it('marks rule cuts at code-point offsets and counts by-eye judgements', async () => {
  render(<Splits />)
  const marker = await screen.findByText('✂ but')
  expect(String(fetchMock.mock.calls[0][0])).toBe('/api/d/bg3_rules/splits?view=sample')
  // The emoji is two UTF-16 units but one code point: the cut still lands before "but".
  expect(marker.previousSibling?.textContent).toBe('Great story 😀 that hooked me for weeks, ')
  expect(marker.nextSibling?.textContent).toBe('but the servers crash every single night for me.')
  expect(screen.getByText('0 of 1 judged · 0 wrong (—; bar under 5%)')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Wrong split' }))
  expect(screen.getByText('1 of 1 judged · 1 wrong (100%; bar under 5%)')).toBeTruthy()
  expect(JSON.parse(localStorage.getItem('unwrapathon.splitJudgements')!)).toEqual({ 'abcdef12-0000': 'wrong' })
  fireEvent.click(screen.getByRole('button', { name: 'Every rule cut' }))
  await screen.findByText('✂ but')
  expect(String(fetchMock.mock.calls.at(-1)![0])).toBe('/api/d/bg3_rules/splits?view=topic')
})
