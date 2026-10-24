import { useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { UnwrappedData } from '../api/types'
import { UnwrappedCard } from './UnwrappedCard'
import { cardTitle } from '../presentation'

export function UnwrappedDeck({ data }: { data: UnwrappedData }) {
  const [index, setIndex] = useState(0)
  const start = useRef<{ x: number; y: number } | null>(null)
  const move = (delta: number) => setIndex((current) => Math.max(0, Math.min(data.cards.length - 1, current + delta)))
  function onKeyDown(event: KeyboardEvent) {
    const target = event.target as HTMLElement
    if (target.closest('input, textarea, select, [contenteditable="true"]')) return
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      event.preventDefault(); move(event.key === 'ArrowRight' ? 1 : -1)
    }
  }
  if (!data.cards.length) return <p className="empty-state">No Unwrapped cards available.</p>
  return <section className="unwrapped-deck" aria-label="Unwrapped story deck" tabIndex={0} onKeyDown={onKeyDown}
    onTouchStart={(event) => { const touch = event.touches[0]; start.current = { x: touch.clientX, y: touch.clientY } }}
    onTouchEnd={(event) => {
      const touch = event.changedTouches[0], previous = start.current
      start.current = null
      if (previous && Math.abs(touch.clientX - previous.x) > 50 && Math.abs(touch.clientX - previous.x) > Math.abs(touch.clientY - previous.y)) move(touch.clientX < previous.x ? 1 : -1)
    }}>
    <p className="muted">{typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches ? 'Swipe or use ← / →' : 'Use ← / →, swipe, or choose a card. No autoplay.'}</p>
    <div className="deck-stage" aria-live="polite" aria-atomic="false"><UnwrappedCard key={data.cards[index].card_id} card={data.cards[index]} window={data.window} /></div>
    <div className="deck-controls"><button disabled={index === 0} onClick={() => move(-1)}>Back</button>
      <p role="status">Card {index + 1} of {data.cards.length}</p><button disabled={index === data.cards.length - 1} onClick={() => move(1)}>Next</button></div>
    <nav className="deck-dots" aria-label="Choose an Unwrapped card">{data.cards.map((card, position) =>
      <button key={card.card_id} aria-label={`Card ${position + 1}: ${cardTitle(card, data.window)}`} aria-current={position === index ? 'step' : undefined}
        onClick={() => setIndex(position)}><span aria-hidden="true">{position + 1}</span></button>)}</nav>
  </section>
}
