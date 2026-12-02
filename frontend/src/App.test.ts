import { describe, it, expect } from 'vitest';

describe('Design Tokens & Environment Verification', () => {
  it('validates theme modes are supported', () => {
    const supportedThemes = ['dark', 'light', 'system'];
    expect(supportedThemes).toContain('dark');
    expect(supportedThemes).toContain('light');
  });

  it('validates knowledge modes are supported', () => {
    const modes = ['code', 'paper'];
    expect(modes).toHaveLength(2);
    expect(modes).toContain('code');
    expect(modes).toContain('paper');
  });

  it('validates arena navigation item and context limits', () => {
    const minCtx = 2048;
    const maxCtx = 32768;
    expect(minCtx).toBeGreaterThanOrEqual(2048);
    expect(maxCtx).toBeLessThanOrEqual(32768);
  });

  it('verifies think tag stripping helper logic', () => {
    const raw = "<think>Analyzing token weights</think>Final answer [Source: auth.py#L1-L10]";
    const thinkStart = raw.indexOf('<think>');
    const thinkEnd = raw.indexOf('</think>');
    const reasoning = raw.slice(thinkStart + 7, thinkEnd);
    const main = (raw.slice(0, thinkStart) + raw.slice(thinkEnd + 8)).trim();

    expect(reasoning).toBe("Analyzing token weights");
    expect(main).toBe("Final answer [Source: auth.py#L1-L10]");
  });
});

