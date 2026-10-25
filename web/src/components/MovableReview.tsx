import { useEffect, useRef, useState } from 'react'
import type { CSSProperties, KeyboardEvent, PointerEvent, ReactNode } from 'react'
import type { ReviewPlacement } from '../visuals/review-layout'

export interface ReviewOffset { x: number; y: number }

interface DragSession {
  pointerId: number
  target: HTMLDivElement
  clientX: number
  clientY: number
  x: number
  y: number
  moved: boolean
}

const constrain = (value: number, size: number, extent: number) => Math.max(12, Math.min(value, Math.max(12, extent - size - 12)))

export function MovableReview({ placement, offset, fieldWidth, fieldHeight, zIndex, selected, active, excluded, compact, fallback, tileStyle, instructionsId, children, onSelect, onMove }: {
  placement: ReviewPlacement
  offset: ReviewOffset
  fieldWidth: number
  fieldHeight: number
  zIndex: number
  selected: boolean
  active: boolean
  excluded: boolean
  compact: boolean
  fallback: boolean
  tileStyle: CSSProperties
  instructionsId: string
  children: ReactNode
  onSelect: () => void
  onMove: (offset: ReviewOffset) => void
}) {
  const drag = useRef<DragSession | null>(null)
  const suppressClick = useRef(false)
  const [dragging, setDragging] = useState(false)
  const x = constrain(placement.x + offset.x, placement.boundsWidth, fieldWidth)
  const y = constrain(placement.y + offset.y, placement.boundsHeight, fieldHeight)

  useEffect(() => () => {
    const session = drag.current
    drag.current = null
    if (session?.target.hasPointerCapture?.(session.pointerId)) session.target.releasePointerCapture(session.pointerId)
    setDragging(false)
  }, [active, placement.x, placement.y, placement.width, placement.height, fieldWidth, fieldHeight])

  const moveTo = (nextX: number, nextY: number) => onMove({
    x: constrain(nextX, placement.boundsWidth, fieldWidth) - placement.x,
    y: constrain(nextY, placement.boundsHeight, fieldHeight) - placement.y,
  })
  function release() {
    const session = drag.current
    drag.current = null
    setDragging(false)
    if (session?.target.hasPointerCapture?.(session.pointerId)) session.target.releasePointerCapture(session.pointerId)
  }
  function pointerDown(event: PointerEvent<HTMLDivElement>) {
    if (!active || event.button !== 0 || !event.isPrimary || drag.current) return
    onSelect()
    suppressClick.current = false
    if ((event.target as Element).closest('a')) return
    event.preventDefault()
    event.currentTarget.focus({ preventScroll: true })
    // Picking up a falling note settles its entrance before it follows the hand.
    for (const animation of event.currentTarget.getAnimations?.() ?? []) animation.finish()
    drag.current = { pointerId: event.pointerId, target: event.currentTarget, clientX: event.clientX, clientY: event.clientY, x, y, moved: false }
    event.currentTarget.setPointerCapture?.(event.pointerId)
  }
  function pointerMove(event: PointerEvent<HTMLDivElement>) {
    const session = drag.current
    if (!session || session.pointerId !== event.pointerId) return
    const dx = event.clientX - session.clientX, dy = event.clientY - session.clientY
    if (!session.moved && Math.hypot(dx, dy) < 4) return
    session.moved = true
    suppressClick.current = true
    setDragging(true)
    event.preventDefault()
    moveTo(session.x + dx, session.y + dy)
  }
  function keyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.target !== event.currentTarget || !active) return
    if (event.key === 'Escape' && drag.current) {
      event.preventDefault(); event.stopPropagation()
      moveTo(drag.current.x, drag.current.y)
      release()
      return
    }
    const step = event.shiftKey ? 30 : 10
    const delta = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[event.key]
    if (delta || event.key === ' ' || event.key === 'Enter') {
      event.preventDefault(); event.stopPropagation()
      onSelect()
      if (delta) moveTo(x + delta[0], y + delta[1])
    }
  }
  return <li className="review-drop-item" data-excluded={excluded} data-compact={compact} data-fallback={fallback} data-selected={selected} data-dragging={dragging}
    style={{ position: 'absolute', left: 0, top: 0, width: placement.boundsWidth, height: placement.boundsHeight, transform: `translate(${x}px, ${y}px)`, zIndex }}>
    <div className={`review-drop-tile${excluded ? ' review-drop-excluded' : ''}`} style={tileStyle} tabIndex={0} role="group"
      aria-label={`${excluded ? 'Excluded fragment' : 'Review note'} ${placement.index + 1}`} aria-describedby={instructionsId}
      onFocus={onSelect} onClick={onSelect} onKeyDown={keyDown} onPointerDown={pointerDown} onPointerMove={pointerMove}
      onPointerUp={(event) => { if (drag.current?.pointerId === event.pointerId) release() }}
      onPointerCancel={(event) => { if (drag.current?.pointerId === event.pointerId) { moveTo(drag.current.x, drag.current.y); release() } }}
      onLostPointerCapture={(event) => { if (drag.current?.pointerId === event.pointerId) release() }}
      onClickCapture={(event) => {
        // A drag consumes its synthetic pointer click, never a later keyboard
        // activation (detail 0), including after a cancelled touch gesture.
        if (suppressClick.current && event.detail > 0) { event.preventDefault(); event.stopPropagation() }
        suppressClick.current = false
      }}
      onDragStart={(event) => event.preventDefault()}>{children}</div>
  </li>
}
