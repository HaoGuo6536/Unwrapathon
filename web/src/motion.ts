import { useEffect, useState } from 'react'
import type { RefObject } from 'react'

export const reducedMotion = () => typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
// Motion runs only where it can be observed and is wanted. Everywhere else (reduced motion,
// test DOMs, old browsers) content renders in its final state from the first paint.
export const canAnimate = () => typeof IntersectionObserver === 'function' && !reducedMotion()
export function webglAvailable(): boolean {
  if (typeof WebGLRenderingContext === 'undefined') return false
  try {
    const canvas = document.createElement('canvas')
    return !!(canvas.getContext('webgl2') || canvas.getContext('webgl'))
  } catch { return false }
}

// True once the element has been at least `threshold` visible; never flips back.
export function useInView(ref: RefObject<Element | null>, enabled: boolean, threshold = 0.3): boolean {
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const element = ref.current
    if (!enabled || seen || !element) return
    const observer = new IntersectionObserver((entries) => { if (entries.some((entry) => entry.isIntersecting)) setSeen(true) }, { threshold })
    observer.observe(element)
    return () => observer.disconnect()
  }, [ref, enabled, seen, threshold])
  return seen
}

export const easeOut = (value: number) => value >= 1 ? 1 : 1 - 2 ** (-10 * value)
