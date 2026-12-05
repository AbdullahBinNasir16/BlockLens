import { describe, expect, it } from 'vitest';
import type { TextClaim } from '../../data/api';
import { ordered, statedText, tally } from './claims';

const claim = (over: Partial<TextClaim>): TextClaim => ({
  kind: 'buy_tax',
  stated: 0,
  quote: 'q',
  source: 'https://coin.example/',
  verdict: 'matches',
  measured: '0%',
  rule: 'r',
  ...over,
});

describe('statedText', () => {
  it('reads supply as tokens and taxes as percent', () => {
    expect(statedText({ kind: 'total_supply', stated: 1_000_000_000 })).toBe('1,000,000,000 tokens');
    expect(statedText({ kind: 'sell_tax', stated: 2.5 })).toBe('2.5%');
    expect(statedText({ kind: 'buy_tax', stated: 0 })).toBe('0%');
  });
  it('says what a claim without a figure means', () => {
    expect(statedText({ kind: 'liquidity_locked', stated: null })).toBe('locked (no percent given)');
    expect(statedText({ kind: 'no_mint', stated: null })).toBe('yes');
  });
});

describe('tally and order', () => {
  const cs = [
    claim({ verdict: 'matches' }),
    claim({ verdict: 'cannot_check' }),
    claim({ verdict: 'contradicts', kind: 'sell_tax' }),
  ];
  it('counts each verdict', () => {
    expect(tally(cs)).toEqual({ contradicts: 1, matches: 1, cannot_check: 1 });
  });
  it('lists contradictions first and leaves the input alone', () => {
    expect(ordered(cs).map((c) => c.verdict)).toEqual(['contradicts', 'matches', 'cannot_check']);
    expect(cs[0].verdict).toBe('matches');
  });
});
