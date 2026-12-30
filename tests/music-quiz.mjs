import assert from 'node:assert/strict';
import { directions, toByn, fallbackRate } from '../src/site/calculator-pricing.js';
import { makePlan } from '../src/site/music-plan.js';
import { questionsFor } from '../src/site/music-questions.js';

for (const locale of ['ru', 'be']) {
  const empty = makePlan({ direction: '', level: '', goal: '', frequency: null }, locale, fallbackRate);
  assert.equal(empty.price, null);
  assert.doesNotMatch(empty.summary, /BYN|undefined|null/);
  for (const { id: direction, tariffs } of directions) {
    const example = makePlan({ direction }, locale, fallbackRate);
    const faq = questionsFor(direction, locale, example);
    assert.ok(faq.length >= 2 && faq.every(([q, a]) => q && a));
    if (direction === 'choir') {
      assert.match(faq.at(-1)[1], /30 BYN.*98 BYN/);
      assert.deepEqual(example.options, [1]);
    }
    for (const level of ['', ...Object.keys(example.levels)]) {
      for (const goal of ['', ...Object.keys(example.goals)]) {
        for (const frequency of [null, undefined, 1, 2, 3]) {
          const plan = makePlan({ direction, level, goal, frequency }, locale, 3.25);
          assert.ok(plan.firstLesson && plan.practice && plan.milestone && plan.advice);
          assert.ok(tariffs.includes(plan.tariff));
          assert.equal(plan.tariff.count, 4 * plan.weekly);
          assert.equal(plan.price, toByn(plan.tariff.usd, 3.25));
          assert.ok(plan.summary.includes(plan.price + ' BYN'));
          assert.doesNotMatch(plan.summary, /undefined|null|NaN/);
          assert.ok(plan.summary.length < 300);
          if (plan.options.includes(frequency)) assert.equal(plan.weekly, frequency);
        }
      }
    }
  }
}
const vocal = (level, frequency) => makePlan({ direction: 'vocal', level, frequency }, 'ru', fallbackRate);
assert.equal(vocal('beginner').price, 395);
assert.equal(vocal('beginner', 1).price, 215);
assert.equal(vocal('advanced').price, 215);
assert.equal(vocal('advanced', 3).price, 580);
assert.equal(vocal('amateur').firstPrice, 35);
console.log('MUSIC QUIZ: OK (RU/BE, 8 directions, 1600 combinations, FAQ, estimates and skipped answers)');
