// How the Build page's ball (YarnHero) follows a hand that holds it. The hand pulls the ball
// straight toward itself on a short leash: the pace is set by how far the hand is ahead and
// eases up and down, so the ball trails the pointer closely and never overshoots it. The
// ball's heading (the side its thread leaves from) swings round to the way it is being
// pulled at a capped rate, so a dragged ball spins, shrinks and lays a smooth thread like a
// free one. Let go and it keeps its heading and pace, then eases back to cruising and steers
// itself again.
export const LEASH = 7      // per second: the pace the hand asks for is its distance × LEASH
export const GRIP = 12      // per second: how fast the pace takes up the hand's pull
export const SETTLE = 1.4   // per second: how fast a released ball eases back to cruising
export const MAX_PACE = 2.4 // box heights per second
export const SWING = 7      // radians per second the heading can turn while held
export const REACH = 1.4    // the ball can be picked up this many radii from its centre

const angleTo = (from: number, to: number) => Math.atan2(Math.sin(to - from), Math.cos(to - from))

export interface Rolling { x: number; y: number; heading: number; pace: number }

// One frame of being held: where the ball moves to, its heading and pace, and how far it
// rolled (which unwinds it). Under the hand (within a quarter radius) it rests.
export function follow(ball: Rolling, hand: [number, number], { radius, height }: { radius: number; height: number }, dt: number) {
  const dx = hand[0] - ball.x, dy = hand[1] - ball.y, gap = Math.hypot(dx, dy)
  const want = gap < radius * 0.25 ? 0 : Math.min(gap * LEASH, MAX_PACE * height)
  const pace = ball.pace + (want - ball.pace) * Math.min(1, dt * GRIP)
  const moved = Math.min(gap, pace * dt), limit = SWING * dt
  const turn = moved ? angleTo(ball.heading, Math.atan2(dy, dx)) : 0
  return {
    x: ball.x + (gap ? dx / gap * moved : 0), y: ball.y + (gap ? dy / gap * moved : 0),
    heading: ball.heading + Math.max(-limit, Math.min(limit, turn)), pace, moved,
  }
}

// A released ball's pace eases back to cruising, from above or below.
export const settle = (pace: number, cruise: number, dt: number) => pace + (cruise - pace) * Math.min(1, dt * SETTLE)

export const grabs = (px: number, py: number, ball: { x: number; y: number }, radius: number) =>
  Math.hypot(px - ball.x, py - ball.y) <= Math.max(radius, 8) * REACH

// Keep the centre inside the box, `inset` from every edge: a fast fling or a hand dragged
// past the edge slides the ball along the wall instead of out of view.
export const inside = (value: number, inset: number, size: number) => Math.max(Math.min(inset, size / 2), Math.min(Math.max(size - inset, size / 2), value))
