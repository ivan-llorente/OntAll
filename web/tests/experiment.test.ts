import assert from "node:assert/strict";
import { test } from "node:test";
import { heading, reading, type Report, type Result } from "../lib/experiment.ts";
import { happened } from "../lib/happened.ts";

const reply = (position: number, outcome: string, more: object = {}) => ({ position, attempt: 1, outcome, item: `q${position}`, item_version: 1, kind: "questions", asked: `Question ${position}`, language: "en", problems: [], trace: [], opened: [], seconds: 1, ...more }) as unknown as Result;
const report = (results: Result[], more: object = {}) => ({ id: 2, repeat: 2, done: results.filter(x => x.attempt === 1).length, not_checked: 0, running: false, names: { markets: { ES: "Spain" }, languages: { en: "English" } }, results, ...more }) as unknown as Report;
const again = (position: number, ...all: string[]) => all.map((outcome, n) => reply(position, outcome, { attempt: n + 2 }));

test("what always fails goes first, and what did not fail again goes last", () => {
  const r = report([reply(1, "fail"), reply(2, "fail"), reply(3, "fail"), reply(4, "pass"), ...again(1, "pass", "pass"), ...again(2, "pass", "fail"), ...again(3, "fail", "error")]), now = reading(r, null);
  assert.deepEqual(now.failed.map(x => [x.position, now.meaning(x)]), [[3, "Always fails"], [2, "Sometimes it passes"], [1, "It did not happen again"]]);
  assert.equal(now.tally(now.failed[0]), "The other 2 times: 0 of 1 pass, 1 without an answer");
  assert.equal(heading(r, now), "3 of 4 questions do not pass, and only 1 always fails");
});
test("the title counts questions, not attempts", () => {
  const title = (results: Result[], more?: object) => { const r = report(results, more); return heading(r, reading(r, null)); };
  assert.equal(title([reply(1, "pass"), reply(2, "pass")]), "All 2 questions pass");
  assert.equal(title([reply(1, "fail")]), "1 of 1 question does not pass");
  assert.equal(title([reply(1, "fail"), ...again(1, "fail", "fail")], { not_checked: 1 }), "1 of 1 question does not pass, and it always fails. 1 was not checked");
  assert.equal(title([], { done: 0 }), "No question gave a result");
  assert.equal(title([], { running: true }), "Experiment 2 is running");
});
test("two experiments are compared by the id of each test or, in the earliest ones, by its words", () => {
  const old = report([reply(1, "fail"), reply(2, "pass", { item_version: 2 }), reply(7, "pass", { item: undefined, asked: "Question 3" }), reply(4, "error")]), now = reading(report([reply(1, "pass"), reply(2, "fail"), reply(3, "pass"), reply(4, "pass"), reply(5, "pass")]), old);
  assert.deepEqual(now.first.map(now.change), ["fixed", "broken", "same", "", ""]);
  assert.deepEqual(now.moved.map(x => x.position), [2]);
});
test("what went wrong, in a sentence", () => {
  const named = { topic: (x: string) => x.toUpperCase(), language: (x: string) => ({ de: "German" })[x] ?? x, market: (x: string) => x }, say = (...problems: object[]) => happened({ problems: problems as never, expected_topic: "fees", opened: ["fees"] }, named);
  assert.equal(say({ kind: "language", got: "de" }), "Only the language fails: it answers in German");
  assert.equal(say({ kind: "missing", what: "5 €" }, { kind: "missing", what: "a month" }), "Right topic. «5 €», «a month» were not found");
  assert.equal(say({ kind: "wrong_topic", what: "fees", got: [] }, { kind: "forbidden", what: "7 €" }), "Opened no topic, instead of FEES. It says «7 €», and it must not");
  assert.equal(say({ kind: "escalation", what: "nothing", got: "pass person_asked" }), "It passes to a person (person asked). Expected: no person comes in");
});
