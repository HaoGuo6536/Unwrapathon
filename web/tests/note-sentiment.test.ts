import { expect, it } from 'vitest'
import { noteSentiment } from '../src/note-sentiment'

it.each([
  ['And what makes your game so fun is the secrets.', 'positive'],
  ['i like to explore and al the little details are very nice', 'positive'],
  ['I just wish the game had coyote time, so it was not as clunky when you had no movement upgrades', 'negative'],
  ["Whenever you think you've discovered everything there's always more.", 'positive'],
  ['Thanks team cherry for the fantastic experience', 'positive'],
  ["There's so much to discover, and the world has this strange, beautiful feeling that makes you want to keep exploring", 'positive'],
  ['The controls are not very good.', 'negative'],
  ['The controls are not at all responsive.', 'negative'],
  ['The controls aren’t really responsive.', 'negative'],
  ['It is not bad.', 'positive'],
  ['No crashes and no lag.', 'positive'],
  ["I didn't have any crashes.", 'positive'],
  ['It runs without any stuttering.', 'positive'],
  ['The controls are clunky.', 'negative'],
  ['The app is buggy and unresponsive.', 'negative'],
  ['The game is crash-free.', 'positive'],
  ['Please fix the loading screen.', 'negative'],
  ['I wish the controls were better.', 'negative'],
  ["I wish it wouldn't crash.", 'negative'],
  ['I wish I had bought this sooner.', 'positive'],
  ['I wish you all the best!', 'positive'],
  ['The game is great but the crashes make it unplayable.', 'negative'],
  ['The game is difficult but I love it.', 'positive'],
  ['Not only fun but also polished.', 'positive'],
  ['It has good music and terrible controls.', 'neutral'],
  ['There are three save slots.', 'neutral'],
  ['I played for 25 hours.', 'neutral'],
  ['constructor __proto__ toString', 'neutral'],
  ['', 'neutral'],
] as const)('classifies the quoted feedback: %s', (quote, expected) => {
  expect(noteSentiment(quote)).toBe(expected)
})
