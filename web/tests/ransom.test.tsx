import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { RansomNote } from '../src/components/RansomNote'
import { fragmentStyle, NOTE_DISCLAIMER, NO_FRAGMENTS_TEXT } from '../src/presentation'
import { json, note, run } from './presentation-fixture'
import { EvidenceLabels } from '../src/components/EvidenceLabels'
afterEach(() => { cleanup(); vi.unstubAllGlobals() })
it.each(['VERIFIED', 'PARTIAL', 'REJECTED'] as const)('shows %s fragments under S8, separately from all failed candidates', (verdict) => {
  const answer = note()
  answer.verification.verdict = verdict
  answer.verification.failures = [{ ...answer.fragments[1], reason: 'NOT_WORD_ALIGNED' }, { record_id: 'missing', quote: 'invented words here', reason: 'ID_UNKNOWN' }]
  const { container } = render(<RansomNote answer={answer} />)
  const tiles = container.querySelectorAll('.ransom-tile')
  expect(tiles).toHaveLength(verdict === 'REJECTED' ? 0 : 2)
  for (const tile of tiles) {
    expect(tile.textContent).not.toContain(answer.fragments[1].quote)
    expect(tile.textContent).toContain('Oct 20, 2026')
    expect(tile.textContent).toContain('Topic: verified')
    expect(tile.textContent).not.toContain('Record:')
    expect(tile.textContent).not.toContain('https://')
    expect(tile.querySelector('.sr-only')?.textContent).toContain('Oct 20, 2026')
    // A tile opens its review on the store itself, in a new tab.
    expect(tile.getAttribute('href')).toMatch(/^https:\/\//)
    expect(tile.getAttribute('target')).toBe('_blank')
    // Tiles carry no check mark; the date and topic remain.
    expect(tile.textContent?.includes('✓')).toBe(false)
  }
  expect(container.querySelector('.ransom-fragments')?.tagName).toBe('OL')
  expect(container.querySelectorAll('.ransom-failures li')).toHaveLength(2)
  expect(screen.getByText('NOT_WORD_ALIGNED')).toBeTruthy()
  expect(screen.getByText(NOTE_DISCLAIMER)).toBeTruthy()
  expect(!!container.querySelector('.is-muted')).toBe(verdict === 'REJECTED')
})
it('uses deterministic text-derived fonts, paper colours and tilt with AA contrast', () => {
  const colours = new Set<string>()
  const luminance = (hex: string) => {
    const rgb = hex.match(/[a-f\d]{2}/gi)!.map((v) => parseInt(v, 16) / 255).map((v) => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
    return rgb[0] * .2126 + rgb[1] * .7152 + rgb[2] * .0722
  }
  for (let i = 0; i < 50; i++) {
    const style = fragmentStyle(`Review fragment ${i}`)
    expect(style).toEqual(fragmentStyle(`Review fragment ${i}`))
    colours.add(String(style.backgroundColor))
    expect((luminance(String(style.backgroundColor)) + .05) / (luminance(String(style.color)) + .05)).toBeGreaterThanOrEqual(4.5)
  }
  expect(colours.size).toBe(4)
})
it('NO_FRAGMENTS is plain text with nearest topic links, never a tile', () => {
  const answer = note(); answer.error = 'NO_FRAGMENTS'
  const { container } = render(<RansomNote answer={answer} />)
  expect(screen.getByText(NO_FRAGMENTS_TEXT)).toBeTruthy()
  // Nearest topics open on the Topics page itself, with a way back to Highlights.
  expect(screen.getByRole('link', { name: 'group' }).getAttribute('href')).toBe('#/topics?topic=group&from=highlights')
  expect(container.querySelector('.ransom-tile')).toBeNull()
  expect(screen.queryByText(NOTE_DISCLAIMER)).toBeNull()
  expect(container.querySelector('.verdict, .verification-note, .is-muted, .answer-meta, ol')).toBeNull()
  expect(screen.getByText(answer.question)).toBeTruthy()
  expect(container.textContent).toContain('Nearest topics:')
})
it('resolves fragment and nearest-topic labels from the loaded themes and topics', async () => {
  const answer = note(); answer.topic_ids = [run.topics![0].topic_id]
  vi.stubGlobal('fetch', vi.fn(async () => json({ topics: run.topics })))
  const { container, rerender } = render(<EvidenceLabels themes={run.themes}><RansomNote answer={answer} /></EvidenceLabels>)
  const theme = run.themes.find((item) => item.theme_id === answer.fragments[0].theme_id)!
  expect(container.querySelector('.fragment-provenance')?.textContent).toContain(theme.label!.label)
  expect(await screen.findByRole('link', { name: run.topics![0].label!.label })).toBeTruthy()
  answer.error = 'NO_FRAGMENTS'
  rerender(<EvidenceLabels themes={run.themes}><RansomNote answer={answer} /></EvidenceLabels>)
  expect(container.textContent).not.toContain('Source:')
  expect(container.textContent).not.toContain('passed')
})
