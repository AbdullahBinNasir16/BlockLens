import { useEffect, useId, useRef } from 'react';
import { createPortal } from 'react-dom';
import { verdictColor, verdictMark } from '../../lib/format';

/* ---------------- Tag / pill ---------------- */

export function Tag({
  children,
  tone = 'neutral',
  solid = false,
  size = 'md',
}: {
  children: React.ReactNode;
  tone?: 'neutral' | 'positive' | 'negative' | 'warn' | 'ink';
  solid?: boolean;
  size?: 'sm' | 'md';
}) {
  return (
    <span className="bl-tag" data-tone={tone} data-solid={solid} data-size={size}>
      {children}
    </span>
  );
}

/* ---------------- Provenance chip ---------------- */

/** Presentational half of the provenance marker. Research sections read the
 *  flag from project context; surfaces outside a project — the screener —
 *  pass it directly. Both render the same chip so the convention holds. */
/** Where a section's numbers come from, on the section itself.
 *  Phase 7: unmissable. Sample data carries a filled amber chip with its
 *  reason in words, not in a tooltip, so nobody can claim to have been
 *  misled; live data carries a green one. Nothing in between. */
export function ProvChip({
  live,
  note,
  why,
  empty = false,
}: {
  live: boolean;
  note?: string;
  why?: string;
  /** nothing is shown at all (an outage, no record): not sample, not live */
  empty?: boolean;
}) {
  return (
    <span
      className="bl-prov"
      data-live={live}
      data-empty={empty}
      role="status"
      title={
        note ??
        (live
          ? 'Fetched live from public sources or the BlockLens API.'
          : 'Illustrative data. Shapes are representative; the numbers are not findings.')
      }
    >
      <span className="bl-prov__dot" aria-hidden="true" />
      <span className="bl-prov__l">{live ? 'Live' : empty ? 'No data' : 'Sample data'}</span>
      {!live && <span className="bl-prov__why">{why ?? 'not live'}</span>}
    </span>
  );
}

/* ---------------- Verdict mark ---------------- */

export function VerdictMark({ status, label }: { status: string; label?: string }) {
  return (
    <span className="bl-verdict" style={{ color: verdictColor[status] }}>
      <span className="bl-verdict__m">{verdictMark[status]}</span>
      {label && <span className="bl-verdict__l">{label}</span>}
    </span>
  );
}

/* ---------------- Section header ---------------- */

export function SectionHead({
  index,
  title,
  sub,
  right,
  id,
}: {
  index: string;
  title: string;
  sub?: string;
  right?: React.ReactNode;
  id?: string;
}) {
  return (
    <header className="bl-sechead" id={id}>
      <div className="bl-sechead__mark">
        <svg viewBox="0 0 40 40" width="34" height="34" aria-hidden="true">
          <circle cx="20" cy="20" r="18" fill="none" stroke="var(--ink)" strokeWidth="1" />
          <text
            x="20"
            y="20"
            textAnchor="middle"
            dominantBaseline="central"
            fontFamily="var(--mono)"
            fontSize="12"
            fill="var(--ink)"
            letterSpacing="0.04em"
          >
            {index}
          </text>
        </svg>
      </div>
      <div className="bl-sechead__body">
        <h2 className="bl-sechead__t display d3">{title}</h2>
        {sub && <p className="bl-sechead__s">{sub}</p>}
      </div>
      {right && <div className="bl-sechead__r">{right}</div>}
    </header>
  );
}

/* ---------------- Stat ---------------- */

export function Stat({
  label,
  value,
  sub,
  tone,
  align = 'left',
}: {
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
  tone?: string;
  align?: 'left' | 'right';
}) {
  return (
    <div className="bl-stat" style={{ textAlign: align }}>
      <span className="bl-stat__l eyebrow">{label}</span>
      <span className="bl-stat__v num" style={tone ? { color: tone } : undefined}>
        {value}
      </span>
      {sub && <span className="bl-stat__s meta">{sub}</span>}
    </div>
  );
}

/* ---------------- Side drawer ---------------- */

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Keyboard behaviour of a modal panel: while `active`, focus moves into
 *  `ref` (its first control, or the panel itself), Tab and Shift+Tab stay
 *  inside it, Escape calls `onClose`, and when it closes focus returns to
 *  whatever had it before. */
export function useModalFocus(
  ref: React.RefObject<HTMLElement>,
  active: boolean,
  onClose: () => void,
  initial: 'panel' | 'first' = 'panel'
) {
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!active) return;
    const opener = document.activeElement as HTMLElement | null;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onCloseRef.current();
        return;
      }
      if (e.key !== 'Tab' || !ref.current) return;
      const els = [...ref.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
      if (!els.length) return;
      const first = els[0];
      const last = els[els.length - 1];
      const at = document.activeElement;
      if (e.shiftKey && (at === first || at === ref.current)) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && (at === last || !ref.current.contains(at))) {
        e.preventDefault();
        first.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    if (initial === 'first') (ref.current?.querySelector<HTMLElement>(FOCUSABLE) ?? ref.current)?.focus();
    else ref.current?.focus();
    return () => {
      window.removeEventListener('keydown', onKey);
      if (opener && opener !== document.body && opener.isConnected) opener.focus();
    };
  }, [active, ref, initial]);
}

export function Drawer({
  open,
  onClose,
  title,
  eyebrow,
  label,
  children,
  width = 460,
}: {
  open: boolean;
  onClose: () => void;
  title: React.ReactNode;
  eyebrow?: string;
  /** the dialog's accessible name, when the visible title holds controls */
  label?: string;
  children: React.ReactNode;
  width?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const ids = useId();
  useModalFocus(ref, open, onClose);

  if (!open) return null;

  /* Portalled to <body> because a drawer opened from inside a sticky or
     transformed ancestor is trapped in that ancestor's stacking context —
     its z-index stops meaning anything, and later content paints over it.
     The screener's query rail is sticky, which is how this surfaced. */
  return createPortal(
    <div className="bl-drawer">
      <button className="bl-drawer__scrim" onClick={onClose} aria-label="Close panel" tabIndex={-1} />
      <div
        className="bl-drawer__panel"
        style={{ width }}
        ref={ref}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={label}
        aria-labelledby={label ? undefined : `${eyebrow ? `${ids}-e ` : ''}${ids}-t`}
      >
        <header className="bl-drawer__head">
          <div>
            {eyebrow && (
              <span className="eyebrow" id={`${ids}-e`}>
                {eyebrow}
              </span>
            )}
            <h2 className="bl-drawer__title" id={`${ids}-t`}>
              {title}
            </h2>
          </div>
          <button className="bl-drawer__x" onClick={onClose} aria-label="Close">
            <svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true">
              <path d="M5 5l10 10M15 5L5 15" stroke="currentColor" strokeWidth="1.4" fill="none" />
            </svg>
          </button>
        </header>
        {/* focusable so a keyboard can scroll a body with no controls in it */}
        <div className="bl-drawer__body" tabIndex={0}>
          {children}
        </div>
      </div>
    </div>,
    document.body
  );
}

/* ---------------- Scrolling table ---------------- */

/** A table that scrolls sideways on narrow screens. It is a named,
 *  focusable region so a keyboard can scroll it even when the table holds
 *  no link or button of its own (WCAG 2.1.1; axe scrollable-region-focusable). */
export function TableWrap({
  label,
  inline = false,
  children,
}: {
  label: string;
  inline?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div
      className={inline ? 'bl-tablewrap bl-tablewrap--inline' : 'bl-tablewrap'}
      role="region"
      aria-label={label}
      tabIndex={0}
    >
      {children}
    </div>
  );
}

/* ---------------- Empty state ---------------- */

export function EmptyNote({ title, detail }: { title: string; detail?: string }) {
  return (
    <div className="bl-empty">
      <svg viewBox="0 0 48 48" width="34" height="34" aria-hidden="true">
        <circle cx="24" cy="24" r="22" fill="none" stroke="var(--rule-strong)" strokeWidth="1" strokeDasharray="3 4" />
        <line x1="16" y1="24" x2="32" y2="24" stroke="var(--ink-4)" strokeWidth="1.2" />
      </svg>
      <div>
        <p className="bl-empty__t">{title}</p>
        {detail && <p className="bl-empty__d meta">{detail}</p>}
      </div>
    </div>
  );
}

/* ---------------- Key/value row ---------------- */

export function KV({ k, v, tone }: { k: string; v: React.ReactNode; tone?: string }) {
  return (
    <div className="bl-kv">
      <span className="bl-kv__k meta">{k}</span>
      <span className="bl-kv__v num" style={tone ? { color: tone } : undefined}>
        {v}
      </span>
    </div>
  );
}
