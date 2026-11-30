import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { apiClient } from '../api/client';
import {
  DECISION_STATUS_LABELS,
  GATE_COPY,
  METHOD_LABELS,
  formatFactValue,
  formatPercent,
  formatTimestamp,
  formatUsd,
  labelForFact,
  pluralize,
  questionForNode,
} from '../lib/labels';
import { ApiError, type CaseBundle, type RegisterEntry, type Role } from '../types/api';
import { SourceDocumentViewer } from './SourceDocumentViewer';

interface CaseViewScreenProps {
  bundle: CaseBundle | null;
  role: Role;
  onRefresh: (caseId: string) => Promise<void>;
  onReclassify?: (caseId: string) => Promise<void>;
  onApprove: (caseId: string, sku: string, note?: string) => Promise<RegisterEntry>;
  onOverrideFact: (caseId: string, factName: string, value: unknown, note: string) => Promise<void>;
  onNavigate: (tab: 'new' | 'drafts' | 'register' | 'audit') => void;
}

export function CaseViewScreen({
  bundle,
  role,
  onApprove,
  onRefresh,
  onReclassify,
  onOverrideFact,
  onNavigate,
}: CaseViewScreenProps) {
  const [reclassifyBusy, setReclassifyBusy] = useState(false);
  const [reclassifyError, setReclassifyError] = useState<string | null>(null);
  const [hoveredFact, setHoveredFact] = useState<string | null>(null);
  const [pinnedFacts, setPinnedFacts] = useState<string[]>([]);
  const [skuInput, setSkuInput] = useState<string>(bundle?.sku ?? '');
  const [approveNote, setApproveNote] = useState<string>('');
  const [approveBusy, setApproveBusy] = useState(false);
  const [approveError, setApproveError] = useState<string | null>(null);
  const [approvedEntry, setApprovedEntry] = useState<RegisterEntry | null>(null);

  const [editingFact, setEditingFact] = useState<string | null>(null);
  const [overrideValue, setOverrideValue] = useState('');
  const [overrideNote, setOverrideNote] = useState('');
  const [overrideError, setOverrideError] = useState<string | null>(null);

  useEffect(() => {
    setSkuInput(bundle?.sku ?? '');
    setApproveError(null);
    setApprovedEntry(null);
    setPinnedFacts([]);
    setHoveredFact(null);
  }, [bundle?.case_id, bundle?.sku]);

  const activeFactNames = useMemo(() => {
    if (hoveredFact) return [hoveredFact];
    return pinnedFacts;
  }, [hoveredFact, pinnedFacts]);

  if (!bundle) {
    return (
      <section className="folio">
        <h1 className="page-title">No case selected</h1>
        <p className="page-lead">Start by classifying a supplier specification.</p>
        <div style={{ marginTop: '14px' }}>
          <button type="button" className="btn btn-primary" onClick={() => onNavigate('new')}>
            Start a new case
          </button>
        </div>
      </section>
    );
  }

  const { result, facts, documents } = bundle;
  const gateInfo = result ? GATE_COPY[result.gate] : null;
  const factEntries = Object.values(facts.facts ?? {});
  const conflicts = facts.conflicts ?? [];
  const missingFacts = facts.missing ?? result?.missing_facts ?? [];

  async function handleApproveSubmit(e: FormEvent) {
    e.preventDefault();
    if (!bundle) return;
    setApproveError(null);
    setApprovedEntry(null);
    if (!skuInput.trim()) {
      setApproveError('Enter a SKU before approving.');
      return;
    }
    setApproveBusy(true);
    try {
      const entry = await onApprove(bundle.case_id, skuInput.trim(), approveNote.trim() || undefined);
      setApprovedEntry(entry);
      setApproveNote('');
    } catch (err) {
      if (err instanceof ApiError) {
        setApproveError(err.detail);
      } else {
        setApproveError('Could not complete approval. Please try again.');
      }
    } finally {
      setApproveBusy(false);
    }
  }

  async function handleOverrideSubmit(e: FormEvent) {
    e.preventDefault();
    if (!bundle || !editingFact) return;
    setOverrideError(null);
    try {
      const original = bundle.facts.facts?.[editingFact]?.value;
      const value = typeof original === 'string' ? overrideValue.trim() : JSON.parse(overrideValue);
      if (original !== null && (typeof value !== typeof original || Array.isArray(value) !== Array.isArray(original))) {
        throw new Error('Keep the same value type when correcting this fact.');
      }
      await onOverrideFact(bundle.case_id, editingFact, value, overrideNote.trim());
      setEditingFact(null);
      setOverrideValue('');
      setOverrideNote('');
    } catch (err) {
      setOverrideError(err instanceof Error ? err.message : 'Could not save fact override.');
    }
  }

  return (
    <section aria-labelledby="case-view-heading">
      <div className="page-header">
        <div style={{ minWidth: 0 }}>
          <h1 id="case-view-heading" className="page-title wrap-anywhere">
            Case {bundle.sku ? `${bundle.sku} · ` : ''}
            <span className="mono" style={{ fontSize: '0.82em', fontWeight: 500 }}>
              {bundle.case_id}
            </span>
          </h1>
          <p className="page-lead">
            Every extracted fact links back to its exact supplier text. Every tariff step shows its
            method, confidence, and legal basis.
          </p>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          <button type="button" className="btn btn-sm" onClick={() => onNavigate('drafts')}>
            Open drafts
          </button>
          <button type="button" className="btn btn-sm" onClick={() => onNavigate('audit')}>
            Case audit log
          </button>
        </div>
      </div>

      {/* Outcome Gate Banner */}
      {result && gateInfo ? (
        <div
          className={`gate-banner gate-banner-${gateInfo.tone}`}
          data-testid="gate-banner"
          role="region"
          aria-label="Classification outcome"
        >
          <div className="gate-banner-top">
            <h2 className="gate-heading">{gateInfo.label}</h2>
            <span className={`badge badge-${gateInfo.tone}`}>
              Overall confidence: {formatPercent(result.overall_confidence)}
            </span>
          </div>
          <p style={{ margin: '6px 0 0', fontSize: '14px' }}>{gateInfo.summary}</p>
          {result.gate_reasons.length > 0 && (
            <ul className="gate-reasons">
              {result.gate_reasons.map((reason, idx) => (
                <li key={idx}>{reason}</li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <div className="alert alert-info" data-testid="gate-banner">
          {documents.length > 0 && onReclassify ? (
            <>
              This case has no current classification (for example, a fact was corrected). Run the
              decision trail again with the current facts before anyone can approve it.{' '}
              <button
                type="button"
                className="btn btn-primary"
                data-testid="reclassify-button"
                disabled={reclassifyBusy}
                onClick={async () => {
                  setReclassifyError(null);
                  setReclassifyBusy(true);
                  try {
                    await onReclassify(bundle.case_id);
                  } catch (err) {
                    setReclassifyError(err instanceof Error ? err.message : 'Classification failed.');
                  } finally {
                    setReclassifyBusy(false);
                  }
                }}
              >
                {reclassifyBusy ? 'Classifying…' : 'Classify again'}
              </button>
              {reclassifyError && (
                <span role="alert" data-testid="reclassify-error">
                  {' '}
                  {reclassifyError}
                </span>
              )}
            </>
          ) : (
            <>
              This case has not been classified yet. Submit a supplier document from New case to run
              the decision trail.
            </>
          )}
        </div>
      )}

      {/* Summary Strip: HTS Code & Duty + Broker Approval */}
      {result && (
        <div className="summary-grid">
          <div className="folio">
            <div className="folio-header">
              <div>
                <h2 className="folio-title">HTS code and duty estimate</h2>
                <p className="folio-subtitle">
                  HTS code: the 10-digit US import tariff code used on customs entries.
                </p>
              </div>
              {result.pack_id && <span className="badge badge-neutral">{result.pack_id}</span>}
            </div>

            <div className="hts-code-display" data-testid="hts-code">
              {result.hts_code ?? 'No code assigned'}
            </div>
            {result.hts_description && (
              <p style={{ margin: '4px 0 0', fontSize: '14px', color: 'var(--ink-secondary)' }}>
                {result.hts_description}
              </p>
            )}

            <div className="duty-meta">
              <div>
                <span className="metric-label">General duty rate</span>
                <span className="metric-value">
                  {result.duty?.general_rate_text ?? 'Not available'}
                </span>
              </div>
              <div>
                <span className="metric-label">Declared value</span>
                <span className="metric-value">
                  {result.duty?.declared_value !== undefined && result.duty?.declared_value !== null
                    ? formatUsd(result.duty.declared_value)
                    : 'Not stated'}
                </span>
              </div>
              <div>
                <span className="metric-label">Estimated duty</span>
                <span className="metric-value">
                  {result.duty?.estimated_amount !== undefined && result.duty?.estimated_amount !== null
                    ? formatUsd(result.duty.estimated_amount)
                    : 'Cannot calculate'}
                </span>
              </div>
              <div>
                <span className="metric-label">Tariff edition</span>
                <span className="metric-value" style={{ fontSize: '13px', fontWeight: 500 }}>
                  {result.tariff_edition}
                </span>
              </div>
            </div>

            {result.duty?.extra_duties && result.duty.extra_duties.length > 0 && (
              <div style={{ marginTop: '12px' }}>
                <span className="metric-label">Possible extra duties</span>
                <ul className="reasons-list" style={{ marginTop: '4px' }}>
                  {result.duty.extra_duties.map((extra, i) => (
                    <li key={i}>
                      <strong>{extra.label}</strong> ({extra.rate_text}
                      {extra.hts_reference ? `, ${extra.hts_reference}` : ''}) — as of {extra.as_of}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="trade-note" data-testid="trade-agreement-note">
              <strong>Important:</strong> Trade-agreement rates (preferential duty reductions) are
              never claimed automatically. A broker must verify origin certificates separately.
            </div>
          </div>

          {/* Approval Panel */}
          <form className="folio" onSubmit={handleApproveSubmit}>
            <div className="folio-header">
              <div>
                <h2 className="folio-title">Broker approval</h2>
                <p className="folio-subtitle">
                  Current role: <strong>{role === 'broker' ? 'Broker' : 'Analyst'}</strong> (sent in{' '}
                  <code className="mono">X-Role</code> header).
                </p>
              </div>
              <span className={`badge ${role === 'broker' ? 'badge-seal' : 'badge-warn'}`}>
                {role === 'broker' ? 'May approve' : 'Approval restricted'}
              </span>
            </div>

            <div className="field-group">
              <label htmlFor="approve-sku" className="field-label">
                SKU to save in register
              </label>
              <input
                id="approve-sku"
                className="input mono"
                type="text"
                required
                value={skuInput}
                onChange={(e) => setSkuInput(e.target.value)}
                placeholder="e.g. TS-204"
              />
            </div>

            <div className="field-group">
              <label htmlFor="approve-note" className="field-label">
                Broker note (optional)
              </label>
              <input
                id="approve-note"
                className="input"
                type="text"
                value={approveNote}
                onChange={(e) => setApproveNote(e.target.value)}
                placeholder="e.g. Verified cotton jersey against supplier sample"
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              data-testid="approve-button"
              disabled={approveBusy || !result.hts_code}
            >
              {approveBusy ? 'Approving…' : 'Approve and save to register'}
            </button>

            {!result.hts_code && (
              <p className="field-hint" style={{ marginTop: '8px' }}>
                Approval is disabled until a 10-digit tariff code is reached.
              </p>
            )}

            {approveError && (
              <div className="alert alert-danger" role="alert" data-testid="approve-error">
                {approveError}
                {approveError.includes('Refresh') && (
                  <button type="button" className="btn btn-sm" onClick={async () => {
                    await onRefresh(bundle.case_id);
                    setApproveError(null);
                    setApprovedEntry(null);
                  }}>Refresh case</button>
                )}
              </div>
            )}

            {approvedEntry && (
              <div className="alert alert-seal" role="status" data-testid="approve-success">
                <strong>Approved:</strong> Saved <span className="mono">{approvedEntry.hts_code}</span>{' '}
                for <span className="mono">{approvedEntry.sku}</span> (version {approvedEntry.version}
                ).{' '}
                <button
                  type="button"
                  className="btn btn-sm"
                  style={{ marginLeft: '8px' }}
                  onClick={() => onNavigate('register')}
                >
                  View in register
                </button>
              </div>
            )}
          </form>
        </div>
      )}

      {/* Two-column Evidence Split: Supplier Document + Extracted Facts | Decision Map */}
      <div className="evidence-split">
        <div className="sticky-col">
          <div className="folio">
            <div className="folio-header">
              <div>
                <h2 className="folio-title">Supplier document</h2>
                <p className="folio-subtitle">
                  Hover or select any fact below to highlight the exact quote it came from.
                </p>
              </div>
            </div>

            <SourceDocumentViewer
              documents={documents}
              facts={facts}
              activeFactNames={activeFactNames}
              onSelectFact={(name) => setPinnedFacts(name ? [name] : [])}
              onFetchOriginal={(docId) =>
                apiClient.fetchOriginal(bundle.case_id, docId, {
                  actor: role === 'broker' ? 'demo-broker' : 'demo-analyst',
                  role,
                })
              }
            />

            {conflicts.length > 0 && (
              <div className="alert alert-danger" style={{ marginTop: '14px' }}>
                <strong>Fact conflicts ({conflicts.length}):</strong>
                <ul className="reasons-list" style={{ marginTop: '6px', color: 'inherit' }}>
                  {conflicts.map((conflict, idx) => (
                    <li key={idx}>
                      <strong>{labelForFact(conflict.name)}:</strong> {conflict.explanation}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {missingFacts.length > 0 && (
              <div className="alert alert-info" style={{ marginTop: '12px' }}>
                <strong>Missing required facts:</strong>{' '}
                {missingFacts.map(labelForFact).join(', ')}.
              </div>
            )}

            <div style={{ marginTop: '16px' }}>
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  marginBottom: '8px',
                }}
              >
                <h3 className="folio-title" style={{ fontSize: '14.5px' }}>
                  Extracted facts ({pluralize(factEntries.length, 'fact')})
                </h3>
                {pinnedFacts.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setPinnedFacts([])}
                  >
                    Clear highlight
                  </button>
                )}
              </div>

              {factEntries.length === 0 ? (
                <p className="field-hint">No facts have been extracted for this case.</p>
              ) : (
                <div className="facts-list">
                  {factEntries.map((fact) => {
                    const isActive = activeFactNames.includes(fact.name);
                    const methodInfo = METHOD_LABELS[fact.method];
                    return (
                      <div key={fact.name}>
                        <div
                          className={`fact-row ${isActive ? 'fact-row-active' : ''}`}
                          onMouseEnter={() => setHoveredFact(fact.name)}
                          onMouseLeave={() => setHoveredFact(null)}
                          onClick={() =>
                            setPinnedFacts((prev) =>
                              prev.length === 1 && prev[0] === fact.name ? [] : [fact.name]
                            )
                          }
                          role="button"
                          tabIndex={0}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              setPinnedFacts((prev) =>
                                prev.length === 1 && prev[0] === fact.name ? [] : [fact.name]
                              );
                            }
                          }}
                        >
                          <div className="fact-row-main">
                            <div className="fact-name">{labelForFact(fact.name)}</div>
                            <div className="fact-val">
                              {formatFactValue(fact.value, fact.unit)}
                            </div>
                            {fact.note && (
                              <div className="field-hint wrap-anywhere" style={{ marginTop: '2px' }}>
                                {fact.note}
                              </div>
                            )}
                          </div>
                          <div className="fact-meta">
                            <span
                              className="badge badge-neutral"
                              title={methodInfo.explanation}
                            >
                              {methodInfo.label}
                            </span>
                            <span className="tabular" style={{ fontSize: '12px', color: 'var(--ink-muted)' }}>
                              {formatPercent(fact.confidence)}
                            </span>
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                setEditingFact(fact.name);
                                setOverrideValue(typeof fact.value === 'string' ? fact.value : JSON.stringify(fact.value));
                                setOverrideNote('');
                                setOverrideError(null);
                              }}
                            >
                              Edit
                            </button>
                          </div>
                        </div>

                        {editingFact === fact.name && (
                          <form
                            onSubmit={handleOverrideSubmit}
                            style={{
                              marginTop: '6px',
                              padding: '10px 12px',
                              border: '1px solid var(--border-strong)',
                              borderRadius: 'var(--radius-md)',
                              background: 'var(--bg-subtle)',
                            }}
                          >
                            <div className="field-group" style={{ marginBottom: '8px' }}>
                              <label className="field-label" htmlFor={`override-val-${fact.name}`}>
                                Corrected value for {labelForFact(fact.name)}
                              </label>
                              <input
                                id={`override-val-${fact.name}`}
                                className="input"
                                required
                                value={overrideValue}
                                onChange={(e) => setOverrideValue(e.target.value)}
                              />
                            </div>
                            <div className="field-group" style={{ marginBottom: '8px' }}>
                              <label className="field-label" htmlFor={`override-note-${fact.name}`}>
                                Reason for correction (recorded in audit log)
                              </label>
                              <input
                                id={`override-note-${fact.name}`}
                                className="input"
                                required
                                value={overrideNote}
                                onChange={(e) => setOverrideNote(e.target.value)}
                                placeholder="e.g. Confirmed on physical garment care label"
                              />
                            </div>
                            {overrideError && (
                              <div className="alert alert-danger" style={{ marginBottom: '8px' }}>
                                {overrideError}
                              </div>
                            )}
                            <div style={{ display: 'flex', gap: '8px' }}>
                              <button type="submit" className="btn btn-primary btn-sm">
                                Save correction
                              </button>
                              <button
                                type="button"
                                className="btn btn-sm"
                                onClick={() => setEditingFact(null)}
                              >
                                Cancel
                              </button>
                            </div>
                          </form>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right column: Decision Map */}
        <div className="decision-trail" aria-label="Decision trail">
          <div className="folio" style={{ paddingBottom: '14px' }}>
            <div className="folio-header" style={{ marginBottom: 0, paddingBottom: 0, borderBottom: 0 }}>
              <div>
                <h2 className="folio-title">
                  Decision map ({pluralize(result?.decisions.length ?? 0, 'step')})
                </h2>
                <p className="folio-subtitle">
                  Each step answers one legal tariff question in order. Hover a step or fact chip to
                  highlight its source text.
                </p>
              </div>
              {result && (
                <span className="field-hint">
                  Classified {formatTimestamp(result.created_at)}
                </span>
              )}
            </div>
          </div>

          {!result || result.decisions.length === 0 ? (
            <div className="folio">
              <p className="field-hint" style={{ margin: 0 }}>
                No decision steps recorded for this case yet.
              </p>
            </div>
          ) : (
            result.decisions.map((decision, idx) => {
              const methodInfo = METHOD_LABELS[decision.method];
              const pct = Math.round(Math.max(0, Math.min(1, decision.confidence)) * 100);
              const fillClass =
                pct >= 85
                  ? 'confidence-fill-high'
                  : pct >= 65
                    ? 'confidence-fill-mid'
                    : 'confidence-fill-low';
              const usedFacts = decision.facts_used ?? [];
              const isCardHighlighted = usedFacts.some((f) => activeFactNames.includes(f));

              return (
                <article
                  key={`${decision.node_id}-${idx}`}
                  className={`decision-card ${isCardHighlighted ? 'decision-card-active' : ''}`}
                  data-testid={`decision-card-${decision.node_id}`}
                  onMouseEnter={() => {
                    if (usedFacts.length > 0) setPinnedFacts(usedFacts);
                  }}
                >
                  <div className="decision-top">
                    <span className="decision-step-num" aria-hidden="true">
                      {idx + 1}
                    </span>
                    <div className="decision-head-text">
                      <h3 className="decision-question">{questionForNode(decision.node_id)}</h3>
                      <div className="decision-answer-row">
                        <span className="decision-answer">{decision.answer}</span>
                        <span className="badge badge-neutral" title={methodInfo.explanation}>
                          {methodInfo.label}
                        </span>
                        <span
                          className={`badge ${
                            decision.status === 'decided'
                              ? 'badge-seal'
                              : decision.status === 'conflict' || decision.status === 'out_of_scope'
                                ? 'badge-danger'
                                : 'badge-warn'
                          }`}
                        >
                          {DECISION_STATUS_LABELS[decision.status]}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="confidence-row">
                    <span className="metric-label" style={{ minWidth: '78px' }}>
                      Confidence
                    </span>
                    <div
                      className="confidence-track"
                      role="progressbar"
                      aria-valuenow={pct}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-label={`Confidence for ${decision.node_id}`}
                    >
                      <div
                        className={`confidence-fill ${fillClass}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    <span className="tabular" style={{ fontSize: '13px', fontWeight: 600, minWidth: '38px', textAlign: 'right' }}>
                      {pct}%
                    </span>
                  </div>

                  {decision.reasons.length > 0 && (
                    <ul className="reasons-list">
                      {decision.reasons.map((reason, rIdx) => (
                        <li key={rIdx} className="wrap-anywhere">
                          {reason}
                        </li>
                      ))}
                    </ul>
                  )}

                  {usedFacts.length > 0 && (
                    <div className="fact-chips" aria-label="Facts used in this decision">
                      {usedFacts.map((factName) => (
                        <button
                          key={factName}
                          type="button"
                          className="fact-chip"
                          onMouseEnter={() => setHoveredFact(factName)}
                          onMouseLeave={() => setHoveredFact(null)}
                          onClick={() => setPinnedFacts([factName])}
                        >
                          Fact: {labelForFact(factName)}
                        </button>
                      ))}
                    </div>
                  )}

                  {decision.legal_refs && decision.legal_refs.length > 0 && (
                    <div>
                      {decision.legal_refs.map((ref, lIdx) => (
                        <details key={lIdx} className="legal-details">
                          <summary>Legal source: {ref.source}</summary>
                          <div className="field-hint" style={{ marginTop: '4px' }}>
                            Edition: {ref.edition}
                          </div>
                          <blockquote className="legal-excerpt">{ref.excerpt}</blockquote>
                          {ref.url && (
                            <div style={{ marginTop: '6px', fontSize: '12.5px' }}>
                              <a
                                href={ref.url}
                                target="_blank"
                                rel="noreferrer"
                                className="wrap-anywhere"
                              >
                                View official tariff source
                              </a>
                            </div>
                          )}
                        </details>
                      ))}
                    </div>
                  )}

                  {decision.similar_rulings && decision.similar_rulings.length > 0 && (
                    <div className="ruling-list" aria-label="Similar past CBP rulings">
                      {decision.similar_rulings.map((ruling) => (
                        <a
                          key={ruling.ruling_no}
                          href={ruling.url}
                          target="_blank"
                          rel="noreferrer"
                          className="ruling-link"
                        >
                          <span className="mono" style={{ fontWeight: 600 }}>
                            CBP {ruling.ruling_no}
                          </span>
                          <span>· {formatPercent(ruling.similarity)} similar</span>
                          {ruling.date && <span>· {ruling.date}</span>}
                        </a>
                      ))}
                    </div>
                  )}
                </article>
              );
            })
          )}
        </div>
      </div>
    </section>
  );
}
