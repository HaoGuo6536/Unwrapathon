import type { ReactNode } from 'react'

// Inline, decorative icons: every use sits beside text, so they are hidden from assistive tech.
export type IconName = 'check-circle' | 'half-circle' | 'x-circle' | 'dash-circle' | 'dot'
  | 'trend-up' | 'trend-down' | 'wave' | 'chevron' | 'quote' | 'info' | 'alert'
// Rings are path arcs rather than <circle>, so the sparkline keeps the only <circle> on a card.
const ring = <path d="M14.25 8a6.25 6.25 0 1 1-12.5 0 6.25 6.25 0 0 1 12.5 0z" />
const paths: Record<IconName, ReactNode> = {
  'check-circle': <>{ring}<path d="m5.2 8.3 1.9 1.9 3.8-4" /></>,
  'half-circle': <>{ring}<path d="M8 1.75a6.25 6.25 0 0 1 0 12.5z" fill="currentColor" stroke="none" /></>,
  'x-circle': <>{ring}<path d="m5.8 5.8 4.4 4.4M10.2 5.8l-4.4 4.4" /></>,
  'dash-circle': <>{ring}<path d="M5.25 8h5.5" /></>,
  dot: <path d="M11 8a3 3 0 1 1-6 0 3 3 0 0 1 6 0z" fill="currentColor" stroke="none" />,
  'trend-up': <><path d="m2 11 4-4 3 3 5-5" /><path d="M10.5 5H14v3.5" /></>,
  'trend-down': <><path d="m2 5 4 4 3-3 5 5" /><path d="M10.5 11H14V7.5" /></>,
  wave: <path d="M1.75 8c2.1-3.4 4.2-3.4 6.25 0s4.15 3.4 6.25 0" />,
  chevron: <path d="m6 3.5 4.5 4.5L6 12.5" />,
  quote: <path d="M3 10.5V7.25A3.25 3.25 0 0 1 6.25 4M3 10.5h2.5V8H3zm6.5 0V7.25A3.25 3.25 0 0 1 12.75 4M9.5 10.5H12V8H9.5z" />,
  info: <>{ring}<path d="M8 7.25V11M8 5.15v.1" /></>,
  alert: <><path d="M8 2 1.75 13h12.5z" /><path d="M8 6.5v3M8 11.15v.1" /></>,
}
export function Icon({ name, size = 16 }: { name: IconName; size?: number }) {
  return <svg className="icon" viewBox="0 0 16 16" width={size} height={size} aria-hidden="true" focusable="false"
    fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>
}
