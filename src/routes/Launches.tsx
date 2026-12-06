import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Icon } from '../components/app/Icons';
import { Drawer } from '../components/primitives/Bits';
import { Explain } from '../components/live/Explain';
import { bandColor, shortAddr, int } from '../lib/format';
import { ProvChip } from '../components/primitives/Bits';
import { SAMPLE_FEED, SNAPSHOT_AT } from '../data/snapshots';
import { fetchFeed, fetchSymbols, riskBand, type Feed, type ForwardRecord, type Launch } from '../lib/live/launches';
import { openScoredStream } from '../lib/live/product';

/* ============================================================
   Fresh Launches — every new Base pool, judged once at minute 5.

   Two signals and only two, because they are what the research can
   defend (backend/reports/model_card_v2.md, model_card_phase6.md).
   A pool that does not meet the scoring conditions shows why, never
   a number.
   ============================================================ */

const POLL_MS = 30_000;
const TOAST_MS = 15_000;
const AGENT_MAX_RISK = 0.2;
type Show = 'scored' | 'all';
type Notify = 'off' | 'on' | 'denied' | 'unsupported';

/* The agent's own buy rule: the only launches worth interrupting someone for. */
const agentWouldBuy = (l: Launch) => l.launch_type === 'launchpad' && l.risk != null && l.risk < AGENT_MAX_RISK;

function ago(iso: string): string {
  const m = (Date.now() - Date.parse(iso)) / 60_000;
  if (m < 60) return `${Math.max(0, Math.round(m))}m`;
  return `${Math.floor(m / 60)}h ${Math.round(m % 60)}m`;
}

const SNAP_DAY = new Date(SNAPSHOT_AT).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });

export function Launches() {
  const nav = useNavigate();
  const [feed, setFeed] = useState<Feed | null>(null);
  const [err, setErr] = useState('');
  const [sample, setSample] = useState(false);
  const gotLive = useRef(false);
  const [show, setShow] = useState<Show>('scored');
  const [names, setNames] = useState<Record<string, { symbol: string; name: string }>>({});
  const [, tick] = useState(0);
  const [push, setPush] = useState<boolean | null>(null);
  const [toasts, setToasts] = useState<Launch[]>([]);
  const [why, setWhy] = useState<Launch | null>(null);
  const [notify, setNotify] = useState<Notify>(() =>
    typeof Notification === 'undefined' ? 'unsupported' : Notification.permission === 'granted' ? 'on' : Notification.permission === 'denied' ? 'denied' : 'off'
  );
  const notifyRef = useRef(notify);
  notifyRef.current = notify;
  const reload = useRef<() => void>(() => undefined);

  /* Push: a newly scored launch arrives over server-sent events. The feed
     is re-read, a toast appears, and, if allowed, a browser notification
     for launches the paper agent itself would buy. */
  useEffect(() => {
    const close = openScoredStream(
      (l) => {
        reload.current();
        setToasts((t) => [l, ...t.filter((x) => x.token !== l.token)].slice(0, 4));
        window.setTimeout(() => setToasts((t) => t.filter((x) => x.token !== l.token)), TOAST_MS);
        if (notifyRef.current === 'on' && agentWouldBuy(l)) {
          try {
            new Notification('BlockLens · low-risk launchpad launch', {
              body: `${shortAddr(l.token, 8, 6)} · score ${(l.risk ?? 0).toFixed(2)} · ${l.buyers_by_cutoff ?? 0} buyers by minute 5`,
              tag: l.token,
            });
          } catch {
            /* notifications are a convenience */
          }
        }
      },
      (ok) => setPush(ok)
    );
    return close;
  }, []);

  const askNotify = useCallback(() => {
    if (typeof Notification === 'undefined') return;
    if (notify === 'on') {
      setNotify('off');
      return;
    }
    Notification.requestPermission().then((p) => setNotify(p === 'granted' ? 'on' : p === 'denied' ? 'denied' : 'off'));
  }, [notify]);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const f = await fetchFeed();
        if (!alive) return;
        setFeed(f);
        gotLive.current = true;
        setSample(false);
        setErr('');
        const want = f.launches.filter((l) => l.status === 'scored').map((l) => l.token);
        const missing = want.filter((t) => !(t in names));
        if (missing.length) {
          const got = await fetchSymbols(missing);
          if (alive) setNames((n) => ({ ...n, ...got }));
        }
      } catch (e) {
        if (!alive) return;
        setErr(e instanceof Error ? e.message : String(e));
        if (!gotLive.current) {
          setFeed(SAMPLE_FEED);
          setSample(true);
        }
      }
    };
    reload.current = load;
    load();
    const t = setInterval(load, POLL_MS);
    const c = setInterval(() => tick((n) => n + 1), 15_000);
    return () => {
      alive = false;
      clearInterval(t);
      clearInterval(c);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const rows = useMemo(() => {
    const all = feed?.launches ?? [];
    return show === 'scored' ? all.filter((l) => l.status === 'scored') : all;
  }, [feed, show]);

  const counts = useMemo(() => {
    const c = { total: 0, scored: 0, waiting: 0, untraded: 0, pulled: 0 };
    for (const l of feed?.launches ?? []) {
      c.total++;
      if (l.status === 'scored') c.scored++;
      else if (l.status.startsWith('waiting')) c.waiting++;
      else if (l.status.includes('no trades')) c.untraded++;
      else if (l.status.includes('pulled')) c.pulled++;
    }
    return c;
  }, [feed]);

  const v = feed?.model.validation;

  return (
    <div className="bl-page">
      <header className="bl-page__head">
        <div>
          <p className="eyebrow">Discovery · Base · {sample ? 'Sample snapshot, not live' : 'Live'}</p>
          <h1 className="display d2">Fresh Launches</h1>
          <p className="bl-page__sub">
            Every new Base Uniswap pool, judged once at its five-minute mark by the two signals
            BlockLens's research supports.
          </p>
        </div>
        <div className="bl-page__headr bl-live">
          {feed && <ProvChip live={!sample} why={`snapshot of ${SNAP_DAY}, not live`} />}
          <span className="bl-live__state" data-status={err ? 'error' : feed ? 'live' : 'loading'}>
            <span className="bl-live__dot" />
            {err ? 'API unreachable' : feed ? 'Live' : 'Connecting'}
          </span>
          <span className="meta num">
            {feed?.last_run ? `Scanned ${ago(feed.last_run)} ago` : '—'}
          </span>
          <span className="bl-live__state" data-status={push ? 'live' : push === false ? 'error' : 'loading'} title="Server-sent events from /api/stream">
            <span className="bl-live__dot" />
            {push ? 'Push on' : push === false ? 'Push off' : 'Push…'}
          </span>
          {notify !== 'unsupported' && (
            <button
              className="bl-fchip"
              data-on={notify === 'on'}
              disabled={notify === 'denied'}
              onClick={askNotify}
              title={
                notify === 'denied'
                  ? 'Notifications are blocked for this site in the browser'
                  : 'Browser notification when a launchpad launch scores under the agent ceiling'
              }
            >
              {notify === 'on' ? 'Notifying' : notify === 'denied' ? 'Notifications blocked' : 'Notify me'}
            </button>
          )}
        </div>
      </header>

      {sample && (
        <p className="bl-samplebar" role="alert">
          <strong>Sample data.</strong> The BlockLens API could not be reached, so this is the feed as it stood when captured on{' '}
          {SNAP_DAY}. Nothing on this page is live until the API answers; the page keeps retrying.
        </p>
      )}

      {toasts.length > 0 && (
        <div className="bl-toasts" role="status" aria-live="polite">
          {toasts.map((l) => (
            <button key={l.token} className="bl-toast" data-buy={agentWouldBuy(l)} onClick={() => setWhy(l)}>
              <span className="bl-toast__k eyebrow">Just scored</span>
              <span className="bl-toast__t num">{names[l.token]?.symbol || shortAddr(l.token, 8, 6)}</span>
              <span className="bl-toast__d meta">
                {l.launch_type === 'launchpad' ? 'launchpad' : 'self-deployed'} · risk{' '}
                <b style={{ color: bandColor[riskBand(l.risk ?? 0)] }}>{(l.risk ?? 0).toFixed(2)}</b>
                {agentWouldBuy(l) ? ' · agent would buy' : ''}
              </span>
            </button>
          ))}
        </div>
      )}

      {feed && (
        <section className="bl-launch__model">
          <div>
            <p className="eyebrow">Buyer-loss risk · {feed.model.version}</p>
            <p className="bl-launch__q">
              Will a buy at the minute-5 price be worth half or less six hours after launch?
            </p>
            <p className="meta">
              <b>Historical validation, research sample</b> (the early work, on small sets; the full evaluation now
              uses the live record below):
            </p>
            <ul className="bl-launch__val meta">
              <li>
                Research sample, in period: PR-AUC <b className="num">{v!.in_period.pr_auc.toFixed(2)}</b>, n ={' '}
                {v!.in_period.tokens} launches, Jan–Apr 2026 (base rate {Math.round(v!.in_period.base_rate * 100)}%;
                a fixed rule checker scores {v!.in_period.rule_checker_pr_auc.toFixed(2)})
              </li>
              <li>
                Research sample, out of time: PR-AUC{' '}
                <b className="num">
                  {(v!.out_of_time.reproduced_pr_auc ?? v!.out_of_time.pr_auc).toFixed(2)}
                </b>
                , n = {v!.out_of_time.tokens} launches only, Mar–Apr, trained before March: too few to claim much
                {v!.out_of_time.reproduced_pr_auc != null && (
                  <> (the model card's {v!.out_of_time.pr_auc.toFixed(2)} could not be reproduced)</>
                )}
              </li>
              <li>
                May–Jul: flagged {v!.regime_check.flagged_at_0_5} of {v!.regime_check.tokens}, catching{' '}
                {v!.regime_check.losses_caught} of {v!.regime_check.losses} losses — few examples, read
                as suggestive
              </li>
            </ul>
          </div>
          <div>
            <p className="eyebrow">Launch type</p>
            <p className="bl-launch__q">Who holds the liquidity?</p>
            <ul className="bl-launch__val meta">
              <li>
                <b>Self-deployed</b>, deployer holds withdrawable liquidity: liquidity was pulled in{' '}
                {feed.model.launch_type_signal.self_deployed_rug_rate_eval} held-out launches
              </li>
              <li>
                <b>Launchpad</b>, minted and locked in one transaction:{' '}
                {feed.model.launch_type_signal.launchpad_rug_rate_eval}
              </li>
            </ul>
          </div>
        </section>
      )}

      {feed?.forward && <ForwardPanel f={feed.forward} />}

      <div className="bl-filters">
        <div className="bl-filters__grp">
          <span className="eyebrow">Show</span>
          <button className="bl-fchip" data-on={show === 'scored'} onClick={() => setShow('scored')}>
            Scored · {counts.scored}
          </button>
          <button className="bl-fchip" data-on={show === 'all'} onClick={() => setShow('all')}>
            All pools · {counts.total}
          </button>
        </div>
        <span className="meta num">
          last 6 hours: {counts.waiting} waiting for minute 5 · {counts.untraded} never traded ·{' '}
          {counts.pulled} drained before minute 5
        </span>
      </div>

      <div className="bl-tablewrap" tabIndex={0}>
        <table className="bl-table bl-table--live">
          <thead>
            <tr>
              <th>Launched</th>
              <th>Token</th>
              <th>Launch type</th>
              <th className="bl-th--r" title="The model's raw output: a ranking, not a probability. Forward, scores ran about four times too high.">Buyer-loss score</th>
              <th className="bl-th--r">Swaps by 5m</th>
              <th className="bl-th--r">Buyers by 5m</th>
              <th className="bl-th--r">Run-up by 5m</th>
              <th>Status</th>
              <th>Why</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((l) => (
              <Row key={l.token} l={l} name={names[l.token]} onOpen={() => nav(`/app/token/${l.token}`)} onWhy={() => setWhy(l)} />
            ))}
            {!rows.length && (
              <tr>
                <td colSpan={10} className="bl-live__empty meta">
                  {err
                    ? `The BlockLens API is not answering (${err}). Start it with: uvicorn blocklens.api.app:app --port 8000`
                    : !feed
                      ? 'Connecting to the live feed…'
                      : 'No scored launches in the window yet. Scores appear five minutes after a pool is created.'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <p className="bl-page__foot meta">
        A score is given once, at launch + 5 minutes, and only to pools that traded by then and still
        held their liquidity. It is a model's estimate from{' '}
        {feed ? int(feed.model.trained_on.tokens) : '…'} labelled 2026 launches, not a finding about
        this token, and launch behaviour on Base has shifted more than once this year. Liquidity-pull
        risk is read from launch type, not from this score.
      </p>

      <Drawer
        open={!!why}
        onClose={() => setWhy(null)}
        eyebrow="Why this score"
        title={why ? <span className="num">{names[why.token]?.symbol || shortAddr(why.token, 10, 6)}</span> : ''}
        width={520}
      >
        {why && (
          <div className="bl-whydrawer">
            <div className="bl-unres__grid">
              <span className="bl-stat">
                <span className="bl-stat__l eyebrow">Buyer-loss risk</span>
                <span className="bl-stat__v num" style={{ color: bandColor[riskBand(why.risk ?? 0)] }}>
                  {why.risk == null ? '—' : why.risk.toFixed(2)}
                </span>
                <span className="bl-stat__s meta">scored {why.scored_at ? `${ago(why.scored_at)} ago` : ''}</span>
              </span>
              <span className="bl-stat">
                <span className="bl-stat__l eyebrow">Launch type</span>
                <span className="bl-stat__v num">{why.launch_type === 'launchpad' ? 'Launchpad' : 'Self-deployed'}</span>
                <span className="bl-stat__s meta">{why.launch_type === 'launchpad' ? 'liquidity locked' : 'liquidity withdrawable'}</span>
              </span>
            </div>
            {why.why ? <Explain why={why.why} /> : <p className="meta">No anatomy was recorded for this launch.</p>}
            <div className="bl-whydrawer__acts">
              <button className="bl-fchip" onClick={() => nav(`/app/token/${why.token}`)}>
                Open token page
              </button>
              <a className="bl-fchip" href={`https://dexscreener.com/base/${why.pool}`} target="_blank" rel="noreferrer">
                DexScreener
              </a>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}

function Row({ l, name, onOpen, onWhy }: { l: Launch; name?: { symbol: string; name: string }; onOpen: () => void; onWhy: () => void }) {
  const band = l.risk == null ? null : riskBand(l.risk);
  return (
    <tr className="bl-tr" onClick={onOpen}>
      <td className="meta num">{ago(l.launch_ts)}</td>
      <td>
        <span className="bl-tokencell__b">
          <span className="bl-tokencell__n">{name?.symbol || shortAddr(l.token, 6, 4)}</span>
          <span className="bl-tokencell__t meta" title={l.token}>
            {name?.name ? `${name.name} · ` : ''}
            {l.dex.replace('uniswap-', 'Uniswap ')}
          </span>
        </span>
      </td>
      <td>
        {l.launch_type ? (
          <span
            className="bl-tag"
            data-size="sm"
            data-tone={l.launch_type === 'self-deployed' ? 'negative' : undefined}
            title={
              l.launch_type === 'self-deployed'
                ? 'The deployer holds withdrawable liquidity'
                : 'Minted and given locked liquidity in one transaction'
            }
          >
            {l.launch_type === 'self-deployed' ? 'Self-deployed · liquidity withdrawable' : 'Launchpad · locked'}
          </span>
        ) : (
          <span className="meta">—</span>
        )}
      </td>
      <td className="bl-td--r">
        {l.risk == null ? (
          <span className="meta">—</span>
        ) : (
          <span className="bl-risk">
            <span className="bl-risk__bar">
              <span style={{ width: `${Math.round(l.risk * 100)}%`, background: bandColor[band!] }} />
            </span>
            <span className="num" style={{ color: bandColor[band!] }}>
              {l.risk.toFixed(2)}
            </span>
          </span>
        )}
      </td>
      <td className="bl-td--r num">{l.swaps_by_cutoff ?? '—'}</td>
      <td className="bl-td--r num">{l.buyers_by_cutoff ?? '—'}</td>
      <td className="bl-td--r num">
        {l.run_up_by_cutoff == null
          ? '—'
          : l.run_up_by_cutoff > 1000
            ? '>1000×'
            : `${l.run_up_by_cutoff.toFixed(l.run_up_by_cutoff < 10 ? 2 : 0)}×`}
      </td>
      <td className="meta">{l.status === 'scored' ? 'Scored at minute 5' : l.status.replace('not scored: ', '')}</td>
      <td>
        {l.why ? (
          <button
            className="bl-whybtn"
            onClick={(e) => {
              e.stopPropagation();
              onWhy();
            }}
            title="The score's anatomy"
          >
            {l.why.drivers.slice(0, 3).map((d) => (
              <span key={d.feature} className="bl-whybtn__dot" data-dir={d.direction} />
            ))}
            why
          </button>
        ) : (
          <span className="meta">—</span>
        )}
      </td>
      <td className="bl-td--act">
        <span className="bl-rowacts">
          <a
            className="bl-iconbtn"
            href={`https://dexscreener.com/base/${l.pool}`}
            target="_blank"
            rel="noreferrer"
            title="Open on DexScreener"
            onClick={(e) => e.stopPropagation()}
          >
            <Icon.Ext size={13} />
          </a>
        </span>
      </td>
    </tr>
  );
}

/* The pre-registered forward record: predictions made before their outcome
   existed. Below the reporting floor it shows counts and says so. */
function ForwardPanel({ f }: { f: ForwardRecord }) {
  const b = f.buyer_loss;
  const ready = !!b.reportable;
  const lt7 = f.launch_type['7d'];
  return (
    <section className="bl-launch__fwd">
      <div className="bl-unres__sech">
        <h2 className="eyebrow">Forward record · predictions made before the outcome existed</h2>
        <span className="meta">
          {f.since ? `since ${new Date(f.since).toISOString().slice(0, 10)}` : 'starting'} · protocol fixed in advance
        </span>
      </div>
      <div className="bl-unres__grid">
        <div className="bl-stat">
          <span className="bl-stat__l eyebrow">Logged</span>
          <span className="bl-stat__v num">{int(f.logged)}</span>
          <span className="bl-stat__s meta">{int(f.scored)} scored at minute 5</span>
        </div>
        <div className="bl-stat">
          <span className="bl-stat__l eyebrow">Resolved at hour 6</span>
          <span className="bl-stat__v num">{int(b.resolved)}</span>
          <span className="bl-stat__s meta">
            {int(b.losses)} buyer losses · floor {f.report_floor.resolved} / {f.report_floor.losses}
          </span>
        </div>
        <div className="bl-stat">
          <span className="bl-stat__l eyebrow">Frozen model, live PR-AUC</span>
          <span className="bl-stat__v num">{ready && b.pr_auc != null ? b.pr_auc.toFixed(2) : '—'}</span>
          <span className="bl-stat__s meta">
            {ready
              ? `n = ${int(b.resolved)} launches, ${int(b.losses)} losses, all since ${
                  f.since ? new Date(f.since).toISOString().slice(0, 10) : 'launch'
                }, scam template included · base rate ${Math.round((b.base_rate ?? 0) * 100)}%, so ${(
                  (b.pr_auc ?? 0) / Math.max(b.base_rate ?? 1, 1e-9)
                ).toFixed(1)}× random · margin over base rate ${b.pr_auc_minus_base_rate_ci
                  ? `${b.pr_auc_minus_base_rate_ci[0].toFixed(2)} to ${b.pr_auc_minus_base_rate_ci[1].toFixed(2)}`
                  : '—'}`
              : 'too early: below the pre-registered floor'}
          </span>
        </div>
        <div className="bl-stat">
          <span className="bl-stat__l eyebrow">Liquidity pulled by day 7</span>
          <span className="bl-stat__v num">
            {lt7?.['self-deployed'] ? `${Math.round(lt7['self-deployed'].rate * 100)}%` : '—'}
          </span>
          <span className="bl-stat__s meta">
            {lt7
              ? `self-deployed (${lt7['self-deployed']?.resolved ?? 0}) vs launchpad ${
                  lt7.launchpad ? `${Math.round(lt7.launchpad.rate * 100)}% (${lt7.launchpad.resolved})` : '—'}`
              : 'first results after 7 days'}
          </span>
        </div>
      </div>
      <AgentRow f={f} />
      <p className="meta" style={{ marginTop: 12 }}>
        Registered evaluation, 20–24 Nov, scam template excluded: this frozen model scores{' '}
        <b className="num">7.7×</b> random (PR-AUC 0.273 on n = 1,601 launches with 57 losses, base rate 3.6%).
        The same features retrained on 11,770 live launches (buyer-loss-live-1, not served) score{' '}
        <b className="num">22.5×</b> on the same launches. With the template excluded by its seed (post hoc, n =
        1,568, 24 losses): 3.1× against 21.7×. The figure above includes the template, which is easy to rank.
        Source: reports/two_models.md.
      </p>
      <p className="meta" style={{ marginTop: 8 }}>
        Correction, 6 Dec 2026: the 16–23 Nov figure shown here before, 5.7× random (n = 3,054, 78 losses), is
        4.1× (n = 3,027, 51 losses) once a variant of the template is excluded. The same frozen model scores
        differently on different windows because the base rate and mix differ, so every figure carries its
        window and n.
      </p>
      {ready && (
        <p className="meta" style={{ marginTop: 12 }}>
          {b.pr_auc_minus_base_rate_ci && b.pr_auc_minus_base_rate_ci[0] > 0
            ? 'The model is beating the base rate on launches it had never seen, as pre-registered.'
            : 'The model is not yet beating the base rate on unseen launches; that is reported as a failure, not hidden.'}
        </p>
      )}
      {(f.block_time_excluded ?? 0) > 0 && (
        <p className="meta" style={{ marginTop: 8 }}>
          {int(f.block_time_excluded!)} predictions are left out of every figure here. Base switched from 2-second
          to 0.2-second blocks on 5 Nov 2026, and until the fix on 16 Nov the feed counted time in blocks: those
          launches were scored at 30 seconds, not 5 minutes, and judged at 36 minutes, not 6 hours. They stay in
          the log; they do not count.
        </p>
      )}
      {ready && b.brier != null && b.brier_base_rate != null && (
        <ul className="bl-launch__val meta" style={{ marginTop: 8 }}>
          {b.brier > b.brier_base_rate && (
            <li>
              Read the score as a ranking, not a probability: it averages{' '}
              {Math.round((b.mean_predicted ?? 0) * 100)}% against {Math.round((b.base_rate ?? 0) * 100)}% observed,
              and its Brier score ({b.brier.toFixed(3)}) is worse than always predicting the base rate (
              {b.brier_base_rate.toFixed(3)}).
            </li>
          )}
          <li>
            Buyer loss is the hour-6 price, which a liquidity pull leaves standing, so pulled pools count as no loss
            here. Check the launch type first: self-deployed pools are the ones that get pulled.
          </li>
        </ul>
      )}
    </section>
  );
}

/* The paper agent: buys at minute 5 only when risk < 0.2 on a launchpad
   launch, sells at hour 6, 3% round-trip cost. Pre-registered (Phase 9). */
function AgentRow({ f }: { f: ForwardRecord }) {
  const p = f.paper_agent?.policies?.headline;
  if (!p) return null;
  const a = p.AGENT ?? { trades: 0 };
  const c = p.CONTROL ?? { trades: 0 };
  const pct = (x?: number) => (x == null ? '—' : `${x > 0 ? '+' : ''}${(x * 100).toFixed(1)}%`);
  const ready = !!p.reportable;
  return (
    <div className="bl-unres__grid" style={{ marginTop: 18 }}>
      <div className="bl-stat">
        <span className="bl-stat__l eyebrow">Paper agent · trades</span>
        <span className="bl-stat__v num">{a.trades}</span>
        <span className="bl-stat__s meta">
          buys only low-risk launchpad launches · floor {f.paper_agent!.floor}
        </span>
      </div>
      <div className="bl-stat">
        <span className="bl-stat__l eyebrow">Agent mean return</span>
        <span className="bl-stat__v num">{ready ? pct(a.mean) : '—'}</span>
        <span className="bl-stat__s meta">
          {ready ? `hit rate ${Math.round((a.hit_rate ?? 0) * 100)}% · after 3% costs` : 'too early: below the floor'}
        </span>
      </div>
      <div className="bl-stat">
        <span className="bl-stat__l eyebrow">Buy-everything control</span>
        <span className="bl-stat__v num">{ready ? pct(c.mean) : '—'}</span>
        <span className="bl-stat__s meta">
          {ready && p.agent_minus_control_ci
            ? `agent − control: ${pct(p.agent_minus_control_ci[0])} to ${pct(p.agent_minus_control_ci[1])}`
            : `${c.trades} control trades so far`}
        </span>
      </div>
    </div>
  );
}
