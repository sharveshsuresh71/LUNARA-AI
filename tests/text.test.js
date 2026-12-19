import test from "node:test";
import assert from "node:assert/strict";
import { chunkPages, retrieve, quoteIsSupported, findQuote, spreadSample } from "../lib/text.js";
import { validateQuizQuestions, validateSummary } from "../lib/validation.js";

const pages = [
  "Photosynthesis is the process by which green plants use sunlight to produce food. Chlorophyll absorbs light energy.",
  "Cellular respiration releases energy from glucose. Mitochondria are the main site of aerobic respiration in cells.",
];

test("chunking preserves PDF page references", () => {
  const chunks = chunkPages(pages, 55, 8);
  assert.ok(chunks.length > 2);
  assert.equal(chunks[0].page, 1);
  assert.equal(chunks.at(-1).page, 2);
});

test("chunking ignores empty pages", () => {
  assert.deepEqual(chunkPages(["", "   ", "Useful content here."], 100), [{ page: 3, text: "Useful content here." }]);
});

test("retrieval ranks the relevant page first", () => {
  const chunks = chunkPages(pages);
  const hits = retrieve(chunks, "mitochondria aerobic respiration energy", 2);
  assert.ok(hits.length);
  assert.equal(hits[0].page, 2);
});

test("quote verification requires exact case-sensitive source wording", () => {
  const source = "Plants use sunlight to produce food.";
  assert.equal(quoteIsSupported("use sunlight to produce food", source), true);
  assert.equal(quoteIsSupported("Plants use moonlight to produce food", source), false);
  assert.equal(quoteIsSupported("plants use sunlight to produce food", source), false);
  assert.equal(quoteIsSupported("short", source), false);
});

test("findQuote returns the source chunk and its page", () => {
  const chunks = chunkPages(pages);
  assert.equal(findQuote("Chlorophyll absorbs light energy.", chunks)?.page, 1);
  assert.equal(findQuote("This sentence was never in the file.", chunks), null);
});

test("spread sampling stays under its character budget", () => {
  const chunks = Array.from({ length: 100 }, (_, i) => ({ page: i + 1, text: "x".repeat(1000) }));
  const sampled = spreadSample(chunks, 10000);
  assert.ok(sampled.length <= 10);
  assert.ok(sampled.length > 1);
});

test("quiz validation rejects fabricated quotes and malformed choices", () => {
  const chunks = chunkPages(pages);
  const valid = { question: "What do plants use?", options: ["Sunlight", "Moonlight", "Sound", "Plastic"], answer_index: 0, explanation: "The passage says sunlight is used.", source_quote: "use sunlight to produce food" };
  const result = validateQuizQuestions([valid, { ...valid, source_quote: "A completely fabricated source quotation." }, { ...valid, options: ["A", "A", "B", "C"] }], chunks);
  assert.equal(result.length, 1);
  assert.equal(result[0].page, 1);
});

test("quiz validation requires four unique options and a valid answer index", () => {
  const chunks = chunkPages(pages);
  const item = { question: "Q?", options: ["A", "B", "C", "D"], answer_index: 4, explanation: "Explanation", source_quote: "use sunlight to produce food" };
  assert.equal(validateQuizQuestions([item], chunks).length, 0);
});

test("summary validation requires exactly five takeaways", () => {
  const base = { overview: "A source-grounded overview.", key_takeaways: ["1", "2", "3", "4", "5", "6"], concepts: [{ name: "Light", explanation: "Energy source." }], definitions: [], revision_notes: [] };
  assert.equal(validateSummary(base).key_takeaways.length, 5);
  assert.equal(validateSummary({ ...base, key_takeaways: ["1", "2"] }), null);
  assert.equal(validateSummary({ ...base, overview: "" }), null);
});
