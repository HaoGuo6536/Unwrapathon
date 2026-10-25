import { describe, expect, it } from 'vitest'
import { follow, grabs, inside, MAX_PACE, settle, SWING } from '../src/visuals/yarn-hand'

const shape = { radius: 20, height: 500 }
const hold = (ball: { x: number; y: number; heading: number; pace: number }, hand: [number, number], frames: number) => {
  let travelled = 0
  for (let i = 0; i < frames; i++) {
    const next = follow(ball, hand, shape, 1 / 60)
    ball = next
    travelled += next.moved
  }
  return { ...ball, travelled }
}

describe('a held yarn ball', () => {
  it('catches up with the hand and rests under it, never overshooting', () => {
    const ball = hold({ x: 100, y: 100, heading: Math.PI, pace: 0 }, [400, 100], 90)
    expect(ball.x).toBeGreaterThan(395)
    expect(ball.x).toBeLessThanOrEqual(400)
    // Rolling is the straight distance pulled, so the thread unwinds by just that much.
    expect(ball.travelled).toBeCloseTo(ball.x - 100, 6)
    expect(follow(ball, [400, 100], shape, 1 / 60).moved).toBe(0)
  })
  it('caps the pace for a hand far away', () => {
    expect(follow({ x: 0, y: 0, heading: 0, pace: 0 }, [5000, 0], shape, 10).pace).toBe(MAX_PACE * shape.height)
  })
  it('swings its heading round at a capped rate, and only while it moves', () => {
    const dt = 1 / 60, next = follow({ x: 100, y: 100, heading: 0, pace: 120 }, [100, 300], shape, dt)
    expect(next.heading).toBeCloseTo(SWING * dt, 9)
    expect(hold({ x: 100, y: 100, heading: 0, pace: 120 }, [100, 300], 30).heading).toBeCloseTo(Math.PI / 2, 6)
    expect(follow({ x: 100, y: 100, heading: 1, pace: 80 }, [102, 100], shape, 1).heading).toBe(1)
  })
})

describe('a released yarn ball', () => {
  it('eases back to cruising from a fling or a stop', () => {
    expect(settle(400, 80, 1 / 60)).toBeLessThan(400)
    expect(settle(400, 80, 1 / 60)).toBeGreaterThan(80)
    expect(settle(0, 80, 1 / 60)).toBeGreaterThan(0)
    expect(settle(400, 80, 10)).toBe(80)
  })
})

describe('picking up and keeping in the box', () => {
  it('grabs within reach of the ball', () => {
    expect(grabs(125, 100, { x: 100, y: 100 }, 20)).toBe(true)
    expect(grabs(130, 100, { x: 100, y: 100 }, 20)).toBe(false)
    // A ball that has nearly unwound still has a hand-sized target.
    expect(grabs(110, 100, { x: 100, y: 100 }, 1)).toBe(true)
  })
  it('slides along the walls', () => {
    expect(inside(-50, 40, 600)).toBe(40)
    expect(inside(700, 40, 600)).toBe(560)
    expect(inside(300, 40, 600)).toBe(300)
    // A box narrower than two insets keeps the ball in its middle.
    expect(inside(0, 40, 60)).toBe(30)
  })
})
