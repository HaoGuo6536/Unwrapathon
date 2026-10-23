import { readFileSync } from 'node:fs'
import type { RansomAnswer, RunArtifact, UnwrappedData } from '../src/api/types'
export const run = JSON.parse(readFileSync('../tests/fixtures/run_fixture.json', 'utf8')) as RunArtifact
const verified = run.themes.find((theme) => theme.theme_id === 'verified')!
export function note(): RansomAnswer {
  return { question: 'Question?', theme_ids: ['verified'], topic_ids: ['group'], window: null, source: 'cache', error: null,
    pool_ids: verified.member_record_ids, verification: structuredClone(verified.verification!),
    fragments: verified.label!.citations.map((citation) => ({ ...citation, theme_id: 'verified', date: '2026-10-20', source_uri: run.records[citation.record_id].source_uri })) }
}
export function deck(): UnwrappedData {
  return { schema_version: 1, dataset: 'fixture', window: { start: '2026-10-01', end: '2026-10-20', days: 20 }, inputs_sha256: {}, fallbacks: ['deck diagnostic'],
    cards: ['C1', 'C4', 'C8'].map((id) => ({ card_id: id, title: `${id} from Oct 1 to Oct 20`, rule: 'countable_feedback', parameters: { min_records: 10 }, scope_record_ids: [], numbers: { reviews: 123 }, topic_id: 'grp_fixture', topic_label: 'Candidate driver', quotes: structuredClone(verified.label!.citations), quote_topic_ids: {}, verification: structuredClone(verified.verification!), withheld: id === 'C4' ? 'Excess below 20 reviews' : null, ...(id === 'C8' ? { note: note() } : {}) })) }
}
export const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
