import { useEffect, useRef, useState } from 'react'
import { canAnimate, easeOut, useInView } from '../motion'

// Counts a number up from zero once it scrolls into view. While it runs, the moving digits
// are hidden from assistive tech and the final value is read instead; afterwards (and
// whenever motion is off) the final text is all that is rendered.
export function CountUp({ value, format, duration = 1100 }: { value: number; format: (value: number) => string; duration?: number }) {
  const [animate] = useState(() => canAnimate() && Number.isFinite(value) && value !== 0)
  const ref = useRef<HTMLSpanElement>(null)
  const seen = useInView(ref, animate, 0.4)
  const [shown, setShown] = useState<number | null>(animate ? 0 : null)
  useEffect(() => {
    if (!animate || !seen) return
    let frame = 0
    const start = performance.now()
    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / duration)
      setShown(progress >= 1 ? null : value * easeOut(progress))
      if (progress < 1) frame = requestAnimationFrame(step)
    }
    frame = requestAnimationFrame(step)
    return () => cancelAnimationFrame(frame)
  }, [animate, seen, value, duration])
  const final = format(value)
  if (shown === null) return <span ref={ref}>{final}</span>
  return <span ref={ref} className="count-up"><span aria-hidden="true">{format(shown)}</span><span className="sr-only">{final}</span></span>
}
