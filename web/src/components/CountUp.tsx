import { useEffect, useRef, useState } from 'react'
import { canAnimate, easeOut, useInView } from '../motion'

// Counts a number up from zero once it scrolls into view (and, in the deck, once its page has
// arrived: `play`). While it runs, the moving digits are hidden from assistive tech and the
// final value is read instead; afterwards (and whenever motion is off) the final text is all
// that is rendered. Frames write the digits straight into the DOM, so counting never
// re-renders the card.
export function CountUp({ value, format, duration = 1100, play = true }: { value: number; format: (value: number) => string; duration?: number; play?: boolean }) {
  const [animate] = useState(() => canAnimate() && Number.isFinite(value) && value !== 0)
  const ref = useRef<HTMLSpanElement>(null), digits = useRef<HTMLSpanElement>(null)
  const seen = useInView(ref, animate, 0.4)
  const [done, setDone] = useState(!animate)
  const formatter = useRef(format)
  useEffect(() => { formatter.current = format })
  useEffect(() => {
    if (!animate || !seen || !play) return
    let frame = 0
    const start = performance.now()
    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / duration)
      if (progress >= 1) return setDone(true)
      if (digits.current) digits.current.textContent = formatter.current(value * easeOut(progress))
      frame = requestAnimationFrame(step)
    }
    frame = requestAnimationFrame(step)
    return () => cancelAnimationFrame(frame)
  }, [animate, seen, play, value, duration])
  const final = format(value)
  if (done) return <span ref={ref}>{final}</span>
  return <span ref={ref} className="count-up"><span aria-hidden="true" ref={digits}>{format(0)}</span><span className="sr-only">{final}</span></span>
}
