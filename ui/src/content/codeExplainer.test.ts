import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { EXCERPTS } from './codeExplainer';

// Vitest runs in the ui folder, so the project root (ch43-observability) is its parent.
const ROOT = resolve(process.cwd(), '..');

describe('code explainer excerpts', () => {
  it('copies every excerpt line from the real source file', () => {
    for (const ex of EXCERPTS) {
      const source = readFileSync(resolve(ROOT, ex.file), 'utf8').split('\n').map((l) => l.trim());
      for (const line of ex.lines) {
        expect(source, `${ex.file} should contain: ${line}`).toContain(line.trim());
      }
    }
  });
});
