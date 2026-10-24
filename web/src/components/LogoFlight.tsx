import { useEffect, useRef } from 'react'
import { webglAvailable } from '../motion'

// A divider strip the 3D mark flies along as the page scrolls. Without WebGL, or if the
// model fails, the strip stays as blank spacing: nothing on the page depends on it.
export function LogoFlight() {
  const band = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = band.current
    if (!element || !webglAvailable()) return
    let dispose: (() => void) | undefined, cancelled = false
    import('../three/logoFlight').then(({ initLogoFlight }) => {
      if (!cancelled) dispose = initLogoFlight(element)
    }).catch(() => { /* Leave the strip blank. */ })
    return () => { cancelled = true; dispose?.() }
  }, [])
  return <div className="logo-flight" data-logo-flight aria-hidden="true" ref={band}><canvas /></div>
}
