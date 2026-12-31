import { describe, expect, it } from 'vitest';
import { GLOSSARY } from './glossary';
import { QUESTIONS } from './quizzes';
import { CRITERIA, IMPLEMENTED, NOT_EXERCISED } from './about';
import { TOOLS_BACKEND, TOOLS_DATA, TOOLS_UI } from './tools';

describe('glossary', () => {
  it('has at least 12 terms, each with a term, a definition and a location', () => {
    expect(GLOSSARY.length).toBeGreaterThanOrEqual(12);
    for (const t of GLOSSARY) {
      expect(t.term.trim()).not.toBe('');
      expect(t.definition.trim()).not.toBe('');
      expect(t.location.trim()).not.toBe('');
    }
  });

  it('has no duplicate terms', () => {
    const names = GLOSSARY.map((t) => t.term);
    expect(new Set(names).size).toBe(names.length);
  });
});

describe('check my understanding', () => {
  it('has at least 7 questions with 4 options each', () => {
    expect(QUESTIONS.length).toBeGreaterThanOrEqual(7);
    for (const q of QUESTIONS) expect(q.options).toHaveLength(4);
  });

  it('has exactly one correct option index inside the options, and an explanation', () => {
    for (const q of QUESTIONS) {
      expect(Number.isInteger(q.correct)).toBe(true);
      expect(q.correct).toBeGreaterThanOrEqual(0);
      expect(q.correct).toBeLessThan(q.options.length);
      expect(new Set(q.options).size).toBe(q.options.length);
      expect(q.explanation.trim()).not.toBe('');
    }
  });

  it('has unique question ids', () => {
    const ids = QUESTIONS.map((q) => q.id);
    expect(new Set(ids).size).toBe(ids.length);
  });
});

describe('about and tools content', () => {
  it('quotes the four README "Not exercised" items and lists the PRD criteria with a status', () => {
    expect(NOT_EXERCISED).toHaveLength(4);
    expect(IMPLEMENTED.length).toBeGreaterThan(0);
    expect(CRITERIA).toHaveLength(4);
    for (const c of CRITERIA) expect(c.status.length).toBeGreaterThan(0);
  });

  it('lists no Azure, Redis, OpenTelemetry or LangChain entries', () => {
    const all = [...TOOLS_BACKEND, ...TOOLS_DATA, ...TOOLS_UI].map((t) => t.name.toLowerCase());
    for (const banned of ['azure', 'redis', 'opentelemetry', 'langchain']) {
      expect(all.some((n) => n.includes(banned))).toBe(false);
    }
  });
});
