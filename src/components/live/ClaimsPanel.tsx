import { useEffect, useState } from 'react';
import type { ClaimsResponse } from '../../data/api';
import { apiGet } from '../../lib/api';
import { KIND_LABEL, STATE_TITLE, VERDICT_LABEL, VERDICT_TONE, ordered, statedText, tally } from '../../lib/live/claims';
import { EmptyNote, ProvChip } from '../primitives/Bits';

/* ============================================================
   What the project says about itself, against what the chain shows
   (the AI text layer, DECISIONS.md 2026-12-04).

   Two rules the panel keeps visible:
   - The model only reads: every claim carries the sentence it was copied
     from, and a link to the page.
   - Every verdict is set by a fixed rule, shown beside it, from GoPlus
     figures. There is no combined score, and nothing here feeds the model.

   Fetched on its own, after the rest of the page, because reading a
   website and a model call can take tens of seconds.
   ============================================================ */

type Load = { state: 'loading' } | { state: 'ok'; value: ClaimsResponse } | { state: 'error'; msg: string };

export function ClaimsPanel({ address }: { address: string }) {
  const [load, setLoad] = useState<Load>({ state: 'loading' });

  useEffect(() => {
    let alive = true;
    setLoad({ state: 'loading' });
    apiGet<ClaimsResponse>(`/api/claims/${address.toLowerCase()}`, 90_000)
      .then((v) => alive && setLoad({ state: 'ok', value: v }))
      .catch((e) => alive && setLoad({ state: 'error', msg: String(e?.message ?? e) }));
    return () => {
      alive = false;
    };
  }, [address]);

  const v = load.state === 'ok' ? load.value : null;
  const t = v ? tally(v.claims) : null;

  return (
    <section className="bl-unres__sec bl-claims" data-state={v?.state ?? load.state}>
      <div className="bl-unres__sech">
        <h2 className="eyebrow">What the project claims{v ? ` · ${STATE_TITLE[v.state]}` : ''}</h2>
        {v?.state === 'checked' ? (
          <ProvChip
            live
            note={`Read from the project's website by ${v.model ?? 'a language model'}; checked against GoPlus by fixed rules`}
          />
        ) : load.state === 'loading' ? (
          <span className="meta">Reading the website…</span>
        ) : (
          <ProvChip live={false} empty why={v ? STATE_TITLE[v.state].toLowerCase() : 'unavailable right now'} />
        )}
      </div>

      {load.state === 'loading' && (
        <p className="meta">Reading the project's website and checking what it states. This can take up to a minute.</p>
      )}
      {load.state === 'error' && (
        <EmptyNote title="The claims could not be fetched" detail={`${load.msg}. Nothing is shown in their place.`} />
      )}

      {v && v.state !== 'checked' && <EmptyNote title={STATE_TITLE[v.state]} detail={v.reason} />}

      {v && v.state === 'checked' && (
        <>
          <p className="bl-claims__lede">
            {v.claims.length === 0 ? (
              v.reason
            ) : (
              <>
                Of <b className="num">{v.claims.length}</b> checkable claim{v.claims.length === 1 ? '' : 's'} on the
                website, <b className="num">{t!.contradicts}</b> {t!.contradicts === 1 ? 'is' : 'are'} contradicted
                by the chain, <b className="num">{t!.matches}</b> match{t!.matches === 1 ? 'es' : ''}, and{' '}
                <b className="num">{t!.cannot_check}</b> cannot be checked.
              </>
            )}
          </p>
          {v.claims.length > 0 && (
            <ul className="bl-claims__list">
              {ordered(v.claims).map((c, i) => (
                <li key={`${c.kind}-${i}`} className="bl-claims__row" data-verdict={c.verdict}>
                  <div className="bl-claims__head">
                    <span className="bl-claims__kind">{KIND_LABEL[c.kind]}</span>
                    <span className="bl-tag" data-tone={VERDICT_TONE[c.verdict]}>
                      {VERDICT_LABEL[c.verdict]}
                    </span>
                  </div>
                  <blockquote className="bl-claims__quote">
                    “{c.quote}”{' '}
                    <a className="meta" href={c.source} target="_blank" rel="noreferrer noopener">
                      source
                    </a>
                  </blockquote>
                  <dl className="bl-claims__vs">
                    <div>
                      <dt className="meta">Website says</dt>
                      <dd className="num">{statedText(c)}</dd>
                    </div>
                    <div>
                      <dt className="meta">GoPlus reports</dt>
                      <dd className="num">{c.measured ?? 'nothing'}</dd>
                    </div>
                  </dl>
                  <p className="meta bl-claims__rule">Rule: {c.rule}.</p>
                </li>
              ))}
            </ul>
          )}
        </>
      )}

      {v && (v.pages.length > 0 || v.dropped > 0 || v.truncated) && (
        <p className="meta bl-claims__foot">
          {v.pages.length > 0 && <>Read {v.pages.length} page{v.pages.length === 1 ? '' : 's'}. </>}
          {v.truncated && <>The site was longer than the model reads; the end was not read. </>}
          {v.dropped > 0 && (
            <>
              {v.dropped} claim{v.dropped === 1 ? '' : 's'} the model returned {v.dropped === 1 ? 'was' : 'were'} dropped
              because {v.dropped === 1 ? 'its' : 'their'} quote is not on the page.{' '}
            </>
          )}
          The model only lists what the page states; it never sees the chain figures or decides a verdict. GoPlus is a
          third party and can be wrong: a contradiction is a disagreement with GoPlus.
        </p>
      )}
    </section>
  );
}
