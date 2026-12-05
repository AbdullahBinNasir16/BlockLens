/* Words and numbers for the AI text layer's claims (DECISIONS.md, 2026-12-04).
   Pure, so the panel's wording is unit-tested. */
import type { ClaimKind, ClaimVerdict, ClaimsResponse, TextClaim } from '../../data/api';

export const KIND_LABEL: Record<ClaimKind, string> = {
  total_supply: 'Total supply',
  buy_tax: 'Buy tax',
  sell_tax: 'Sell tax',
  liquidity_locked: 'Liquidity locked',
  ownership_renounced: 'Ownership renounced',
  no_mint: 'No minting',
};

export const VERDICT_LABEL: Record<ClaimVerdict, string> = {
  matches: 'Matches the chain',
  contradicts: 'Contradicted by the chain',
  cannot_check: 'Cannot be checked',
};

/** bl-tag tones */
export const VERDICT_TONE: Record<ClaimVerdict, 'positive' | 'negative' | 'ink'> = {
  matches: 'positive',
  contradicts: 'negative',
  cannot_check: 'ink',
};

export const STATE_TITLE: Record<ClaimsResponse['state'], string> = {
  checked: 'Checked',
  no_website: 'No website',
  no_text: 'Nothing readable',
  unavailable: 'Unavailable',
  over_budget: 'Paused for today',
  off: 'Off on this server',
};

/** What the website said, as a short figure. */
export function statedText(c: Pick<TextClaim, 'kind' | 'stated'>): string {
  if (c.stated == null) return c.kind === 'liquidity_locked' ? 'locked (no percent given)' : 'yes';
  if (c.kind === 'total_supply') return `${c.stated.toLocaleString('en-US', { maximumFractionDigits: 0 })} tokens`;
  return `${+c.stated.toFixed(2)}%`;
}

/** Verdict counts, contradictions first: the order the panel lists them in. */
export function tally(claims: TextClaim[]): Record<ClaimVerdict, number> {
  const t: Record<ClaimVerdict, number> = { contradicts: 0, matches: 0, cannot_check: 0 };
  for (const c of claims) t[c.verdict] += 1;
  return t;
}

const ORDER: ClaimVerdict[] = ['contradicts', 'matches', 'cannot_check'];

export function ordered(claims: TextClaim[]): TextClaim[] {
  return [...claims].sort((a, b) => ORDER.indexOf(a.verdict) - ORDER.indexOf(b.verdict));
}
