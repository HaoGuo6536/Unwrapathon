import { afinn165 } from 'afinn-165'

export type NoteSentiment = 'positive' | 'negative' | 'neutral'

const negators = new Set(["aren't", "can't", "couldn't", "didn't", "doesn't", "don't", "isn't", "wasn't", "weren't", "won't", "wouldn't", 'cannot', 'not', 'no', 'never', 'neither', 'nothing', 'without', 'hardly', 'barely'])
const modifiers = new Set(['a', 'an', 'the', 'any', 'at', 'all', 'as', 'so', 'very', 'really', 'quite', 'that', 'too', 'particularly', 'especially', 'much', 'more', 'less', 'to', 'have', 'had', 'has'])

// A local English heuristic for paper colors, never evidence verification or a
// replacement for the author's overall rating. Unrecognized text stays neutral.
const lexicon: Readonly<Record<string, number>> = {
  ...afinn165,
  // These are usually factual game/software terms rather than opinions.
  save: 0, saved: 0, saves: 0, kill: 0, kills: 0, killed: 0, die: 0, died: 0, death: 0,
  wish: 0, want: 0, feeling: 0,
  bug: -2, bugs: -2, buggy: -2, clunky: -2, crash: -3, crashes: -3, crashed: -3,
  crashing: -3, lag: -2, laggy: -2, stutter: -2, stutters: -2, stuttering: -2,
  unplayable: -4, unresponsive: -2, repetitive: -2, grindy: -1,
  smooth: 2, intuitive: 2, responsive: 2, immersive: 2, polished: 2, replayable: 2,
  'bug-free': 2, 'crash-free': 3, 'lag-free': 2,
  explore: 1, exploring: 1, discover: 1, discovered: 1,
}

function clauseScore(text: string): number {
  const tokens = text.match(/[\p{L}\p{N}]+(?:['-][\p{L}\p{N}]+)*/gu) ?? []
  let score = 0
  for (let cursor = 0; cursor < tokens.length; cursor++) {
    const token = tokens[cursor]
    if (negators.has(token) || !Object.hasOwn(lexicon, token)) continue
    let value = lexicon[token]
    // Negation reaches through modifiers, but not across another subject/verb.
    for (let index = cursor - 1; index >= Math.max(0, cursor - 4); index--) {
      if (negators.has(tokens[index])) { value = -value; break }
      if (!modifiers.has(tokens[index])) break
    }
    score += value
  }
  // A wish for a missing feature is a complaint even when it includes positive
  // words such as "better" or a negated problem such as "not as clunky".
  const improvement = /\b(?:i|we)\s+(?:(?:just|really)\s+)?wish\b.*\b(?:had|was|were|could|would|did)(?:n't)?\b|\b(?:if only|would be better if|could use)\b|\bplease\s+(?:fix|add|improve|change)\b/.test(text)
  const earlierDiscovery = /\b(?:bought|played|found|discovered|installed|tried)\b.*\b(?:sooner|earlier)\b/.test(text)
  if (improvement && !earlierDiscovery) return Math.min(-2, score - 4)
  if (earlierDiscovery && /\bwish\b/.test(text)) return Math.max(2, score)
  return score
}

export function noteSentiment(quote: string): NoteSentiment {
  const text = quote.toLowerCase().replace(/[‘’]/g, "'")
  let score = 0
  for (const sentence of text.split(/[.!?;\n]+/)) {
    const clauses = sentence.split(/\b(?:but|however|yet)\b/)
    score += clauses.reduce((total, clause, index) => total + clauseScore(clause) * (clauses.length === 1 ? 1 : index === clauses.length - 1 ? 1.5 : .5), 0)
  }
  return score > 0 ? 'positive' : score < 0 ? 'negative' : 'neutral'
}
