import { useState } from 'react';
import { formatPercent, formatTimestamp, pluralize } from '../lib/labels';
import type { EvalReport } from '../types/api';

interface EvaluationScreenProps {
  reports: EvalReport[];
  isDemoMode: boolean;
}

/**
 * Strictly opt-in layout preview placeholder when no real backend evaluation report exists yet.
 * Never presented as real CBP evaluation metrics.
 */
const LAYOUT_PREVIEW_PLACEHOLDER: EvalReport[] = [
  {
    run_id: 'placeholder-layout-preview',
    created_at: '2026-11-29T07:00:00Z',
    tariff_edition: 'Layout preview only (not a real run)',
    system: 'tariff_trail',
    pack_id: null,
    n_cases: 0,
    accuracy_4: 0.92,
    accuracy_6: 0.86,
    accuracy_10: 0.78,
    abstain_rate: 0.22,
    accuracy_when_ready: 0.94,
    calibration_buckets: [
      { conf_lo: 0.5, conf_hi: 0.65, accuracy: 0.58, n: 10 },
      { conf_lo: 0.65, conf_hi: 0.8, accuracy: 0.74, n: 18 },
      { conf_lo: 0.8, conf_hi: 0.9, accuracy: 0.86, n: 24 },
      { conf_lo: 0.9, conf_hi: 1.0, accuracy: 0.95, n: 32 },
    ],
    notes: ['Illustrative placeholder numbers to preview the chart layout before eval/ runs.'],
  },
  {
    run_id: 'placeholder-layout-preview',
    created_at: '2026-11-29T07:00:00Z',
    tariff_edition: 'Layout preview only (not a real run)',
    system: 'plain_llm_baseline',
    pack_id: null,
    n_cases: 0,
    accuracy_4: 0.79,
    accuracy_6: 0.66,
    accuracy_10: 0.48,
    abstain_rate: 0.04,
    accuracy_when_ready: 0.49,
    calibration_buckets: [
      { conf_lo: 0.5, conf_hi: 0.65, accuracy: 0.35, n: 8 },
      { conf_lo: 0.65, conf_hi: 0.8, accuracy: 0.44, n: 14 },
      { conf_lo: 0.8, conf_hi: 0.9, accuracy: 0.52, n: 29 },
      { conf_lo: 0.9, conf_hi: 1.0, accuracy: 0.58, n: 33 },
    ],
    notes: ['Illustrative placeholder numbers to preview the chart layout before eval/ runs.'],
  },
];

function CalibrationChart({
  ours,
  baseline,
}: {
  ours?: EvalReport;
  baseline?: EvalReport;
}) {
  const width = 520;
  const height = 280;
  const padL = 48;
  const padR = 20;
  const padT = 18;
  const padB = 42;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const toX = (v: number) => padL + Math.max(0, Math.min(1, v)) * plotW;
  const toY = (v: number) => padT + (1 - Math.max(0, Math.min(1, v))) * plotH;

  const toPoints = (report?: EvalReport) => {
    const buckets = report?.calibration_buckets ?? [];
    return buckets
      .map((b) => {
        const mid = ((b.conf_lo ?? 0) + (b.conf_hi ?? 0)) / 2;
        return { x: toX(mid), y: toY(b.accuracy ?? 0), mid, acc: b.accuracy ?? 0, n: b.n ?? 0 };
      })
      .sort((a, b) => a.mid - b.mid);
  };

  const ourPts = toPoints(ours);
  const basePts = toPoints(baseline);
  const ticks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div style={{ width: '100%', overflowX: 'auto' }}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        style={{ width: '100%', maxWidth: '600px', height: 'auto', display: 'block' }}
        role="img"
        aria-label="Calibration chart comparing stated confidence against actual accuracy"
      >
        {/* Grid lines */}
        {ticks.map((t) => (
          <g key={t}>
            <line
              x1={padL}
              y1={toY(t)}
              x2={width - padR}
              y2={toY(t)}
              stroke="var(--border-hairline)"
              strokeDasharray={t === 0 ? undefined : '3 3'}
            />
            <text
              x={padL - 8}
              y={toY(t) + 4}
              textAnchor="end"
              fontSize="11"
              fill="var(--ink-muted)"
            >
              {Math.round(t * 100)}%
            </text>
            <text
              x={toX(t)}
              y={height - padB + 18}
              textAnchor="middle"
              fontSize="11"
              fill="var(--ink-muted)"
            >
              {Math.round(t * 100)}%
            </text>
          </g>
        ))}

        {/* Perfect calibration diagonal */}
        <line
          x1={toX(0)}
          y1={toY(0)}
          x2={toX(1)}
          y2={toY(1)}
          stroke="var(--border-strong)"
          strokeWidth="1.5"
          strokeDasharray="5 4"
        />

        {/* Baseline line */}
        {basePts.length > 1 && (
          <polyline
            fill="none"
            stroke="var(--warn-ink)"
            strokeWidth="2.2"
            points={basePts.map((p) => `${p.x},${p.y}`).join(' ')}
          />
        )}
        {basePts.map((p, i) => (
          <circle key={`b-${i}`} cx={p.x} cy={p.y} r="4" fill="var(--warn-ink)">
            <title>
              Plain LLM baseline: {Math.round(p.mid * 100)}% confidence → {Math.round(p.acc * 100)}%
              actual accuracy (n={p.n})
            </title>
          </circle>
        ))}

        {/* Tariff Trail line */}
        {ourPts.length > 1 && (
          <polyline
            fill="none"
            stroke="var(--brand)"
            strokeWidth="2.6"
            points={ourPts.map((p) => `${p.x},${p.y}`).join(' ')}
          />
        )}
        {ourPts.map((p, i) => (
          <circle key={`o-${i}`} cx={p.x} cy={p.y} r="4.5" fill="var(--brand)">
            <title>
              Tariff Trail: {Math.round(p.mid * 100)}% confidence → {Math.round(p.acc * 100)}%
              actual accuracy (n={p.n})
            </title>
          </circle>
        ))}

        {/* Axis labels */}
        <text
          x={padL + plotW / 2}
          y={height - 6}
          textAnchor="middle"
          fontSize="12"
          fill="var(--ink-secondary)"
        >
          Stated confidence
        </text>
        <text
          x={14}
          y={padT + plotH / 2}
          textAnchor="middle"
          fontSize="12"
          fill="var(--ink-secondary)"
          transform={`rotate(-90 14 ${padT + plotH / 2})`}
        >
          Actual accuracy
        </text>
      </svg>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '16px', marginTop: '10px', fontSize: '13px' }}>
        <span>
          <span style={{ display: 'inline-block', width: 12, height: 3, background: 'var(--brand)', verticalAlign: 'middle', marginRight: 6 }} />
          Tariff Trail
        </span>
        <span>
          <span style={{ display: 'inline-block', width: 12, height: 3, background: 'var(--warn-ink)', verticalAlign: 'middle', marginRight: 6 }} />
          Plain LLM baseline
        </span>
        <span>
          <span style={{ display: 'inline-block', width: 12, height: 0, borderTop: '2px dashed var(--border-strong)', verticalAlign: 'middle', marginRight: 6 }} />
          Perfect calibration
        </span>
      </div>
    </div>
  );
}

export function EvaluationScreen({ reports, isDemoMode }: EvaluationScreenProps) {
  const [showPlaceholder, setShowPlaceholder] = useState(false);

  const hasRealReports = reports.length > 0;
  const activeReports = hasRealReports
    ? reports
    : showPlaceholder
      ? LAYOUT_PREVIEW_PLACEHOLDER
      : [];

  const ours = activeReports.find((r) => r.system === 'tariff_trail');
  const baseline = activeReports.find((r) => r.system === 'plain_llm_baseline');

  return (
    <section aria-labelledby="eval-heading">
      <div className="page-header">
        <div>
          <h1 id="eval-heading" className="page-title">
            Evaluation: Tariff Trail vs plain LLM baseline
          </h1>
          <p className="page-lead">
            Tested against real US Customs (CBP) rulings that the system has never seen. Tracks
            accuracy at 4, 6, and 10 digits, how often each system says &ldquo;not sure&rdquo;,
            accuracy when marked ready for approval, and confidence calibration.
          </p>
        </div>
      </div>

      {!hasRealReports && (
        <div className="folio" data-testid="eval-empty-state">
          <div className="alert alert-info" style={{ marginTop: 0 }}>
            <strong>No live evaluation report loaded.</strong>{' '}
            {isDemoMode
              ? 'Demo mode is active (VITE_API_BASE is empty), and Tariff Trail never fabricates fake evaluation metrics. Connect the backend API after running the eval/ suite to view real CBP ruling accuracy.'
              : 'The API has not published an evaluation run yet. Run the eval/ harness and refresh this page.'}
          </div>

          <div style={{ marginTop: '14px' }}>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setShowPlaceholder((v) => !v)}
            >
              {showPlaceholder
                ? 'Hide layout preview'
                : 'Preview chart layout with placeholder data (not real results)'}
            </button>
          </div>
        </div>
      )}

      {activeReports.length > 0 && (
        <>
          {!hasRealReports && (
            <div className="alert alert-warn" style={{ marginBottom: '16px' }}>
              <strong>Layout preview only — not real evaluation results.</strong> Connect the real
              API (<code className="mono">GET /eval/latest</code>) to display measured CBP ruling
              scores.
            </div>
          )}

          <div className="folio">
            <div className="folio-header">
              <div>
                <h2 className="folio-title">Side-by-side accuracy comparison</h2>
                <p className="folio-subtitle">
                  {ours
                    ? `Run ${ours.run_id} · ${pluralize(ours.n_cases, 'case')} · ${formatTimestamp(ours.created_at)}`
                    : 'Comparison table'}
                </p>
              </div>
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Tariff Trail</th>
                    <th>Plain LLM baseline</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>4-digit heading accuracy</td>
                    <td className="tabular" style={{ fontWeight: 600 }}>
                      {formatPercent(ours?.accuracy_4)}
                    </td>
                    <td className="tabular">{formatPercent(baseline?.accuracy_4)}</td>
                  </tr>
                  <tr>
                    <td>6-digit subheading accuracy</td>
                    <td className="tabular" style={{ fontWeight: 600 }}>
                      {formatPercent(ours?.accuracy_6)}
                    </td>
                    <td className="tabular">{formatPercent(baseline?.accuracy_6)}</td>
                  </tr>
                  <tr>
                    <td>10-digit full HTS code accuracy</td>
                    <td className="tabular" style={{ fontWeight: 600 }}>
                      {formatPercent(ours?.accuracy_10)}
                    </td>
                    <td className="tabular">{formatPercent(baseline?.accuracy_10)}</td>
                  </tr>
                  <tr>
                    <td>Says &ldquo;not sure&rdquo; (abstain / escalate rate)</td>
                    <td className="tabular">{formatPercent(ours?.abstain_rate)}</td>
                    <td className="tabular">{formatPercent(baseline?.abstain_rate)}</td>
                  </tr>
                  <tr>
                    <td>Accuracy when marked &ldquo;Ready for broker approval&rdquo;</td>
                    <td className="tabular" style={{ fontWeight: 600 }}>
                      {formatPercent(ours?.accuracy_when_ready)}
                    </td>
                    <td className="tabular">{formatPercent(baseline?.accuracy_when_ready)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div className="folio">
            <div className="folio-header">
              <div>
                <h2 className="folio-title">Confidence calibration chart</h2>
                <p className="folio-subtitle">
                  A well-calibrated system stays close to the dashed diagonal: when it says 90%
                  confident, it is right about 90% of the time.
                </p>
              </div>
            </div>
            <CalibrationChart ours={ours} baseline={baseline} />
          </div>
        </>
      )}
    </section>
  );
}
