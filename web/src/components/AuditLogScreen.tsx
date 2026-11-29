import { useState } from 'react';
import { formatTimestamp, pluralize } from '../lib/labels';
import type { AuditEvent, AuditVerifyResponse } from '../types/api';

interface AuditLogScreenProps {
  events: AuditEvent[];
  activeCaseId: string | null;
  filterByCase: boolean;
  onToggleFilter: (byCase: boolean) => void;
  onVerify: () => Promise<AuditVerifyResponse>;
}

export function AuditLogScreen({
  events,
  activeCaseId,
  filterByCase,
  onToggleFilter,
  onVerify,
}: AuditLogScreenProps) {
  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState<AuditVerifyResponse | null>(null);
  const [verifyError, setVerifyError] = useState<string | null>(null);

  async function handleVerify() {
    setVerifying(true);
    setVerifyError(null);
    try {
      const res = await onVerify();
      setVerifyResult(res);
    } catch (err) {
      setVerifyError(err instanceof Error ? err.message : 'Could not verify the audit log.');
    } finally {
      setVerifying(false);
    }
  }

  return (
    <section aria-labelledby="audit-heading">
      <div className="page-header">
        <div>
          <h1 id="audit-heading" className="page-title">
            Audit log
          </h1>
          <p className="page-lead">
            Every fact extraction, classification, approval, denial, and revert is recorded in an
            append-only hash chain. Each event includes the hash of the previous event so edits to
            history are detectable.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          data-testid="verify-audit-button"
          disabled={verifying}
          onClick={handleVerify}
        >
          {verifying ? 'Checking…' : 'Check the log has not been altered'}
        </button>
      </div>

      {verifyResult && (
        <div
          className={`alert ${verifyResult.ok ? 'alert-seal' : 'alert-danger'}`}
          role="status"
          data-testid="audit-verify-result"
          style={{ marginBottom: '16px', marginTop: 0 }}
        >
          {verifyResult.ok ? (
            <>
              <strong>Log verified:</strong> Every event hash matches the previous event. No
              alterations were detected across the chain.
            </>
          ) : (
            <>
              <strong>Alteration detected:</strong> The hash chain broke at sequence{' '}
              <span className="mono">#{verifyResult.first_bad_seq}</span>.
            </>
          )}
        </div>
      )}

      {verifyError && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: '16px' }}>
          {verifyError}
        </div>
      )}

      <div className="folio">
        <div className="folio-header">
          <div>
            <h2 className="folio-title">
              Event timeline ({pluralize(events.length, 'event')})
            </h2>
            <p className="folio-subtitle">
              Newest events appear first. Denied permission attempts are highlighted.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '6px' }}>
            <button
              type="button"
              className={`btn btn-sm ${!filterByCase ? 'btn-primary' : ''}`}
              onClick={() => onToggleFilter(false)}
            >
              All events
            </button>
            <button
              type="button"
              className={`btn btn-sm ${filterByCase ? 'btn-primary' : ''}`}
              disabled={!activeCaseId}
              onClick={() => onToggleFilter(true)}
            >
              Current case only
            </button>
          </div>
        </div>

        {events.length === 0 ? (
          <p className="field-hint" style={{ margin: 0 }}>
            No audit events recorded for this filter.
          </p>
        ) : (
          <div className="audit-list">
            {events.map((ev) => {
              const isDenied = ev.event_type === 'action_denied';
              return (
                <article
                  key={ev.seq}
                  className={`audit-item ${isDenied ? 'audit-item-denied' : ''}`}
                  data-testid={`audit-event-${ev.event_type}`}
                >
                  <div className="audit-row-top">
                    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px' }}>
                      <span className="mono" style={{ fontWeight: 600 }}>
                        #{ev.seq}
                      </span>
                      <span className={`badge ${isDenied ? 'badge-danger' : 'badge-neutral'}`}>
                        {ev.event_type.replace(/_/g, ' ')}
                      </span>
                      <span style={{ fontSize: '13.5px', fontWeight: 500 }}>
                        {ev.actor.name} ({ev.actor.role})
                      </span>
                      {ev.case_id && (
                        <span className="mono" style={{ fontSize: '12px', color: 'var(--ink-muted)' }}>
                          case: {ev.case_id}
                        </span>
                      )}
                    </div>
                    <span className="field-hint">{formatTimestamp(ev.ts)}</span>
                  </div>

                  {ev.details && Object.keys(ev.details).length > 0 && (
                    <div style={{ marginTop: '6px', fontSize: '13.5px' }} className="wrap-anywhere">
                      {Object.entries(ev.details).map(([k, v]) => (
                        <span key={k} style={{ marginRight: '12px' }}>
                          <strong>{k}:</strong> {typeof v === 'object' ? JSON.stringify(v) : String(v)}
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="hash-line">
                    hash: {ev.hash.slice(0, 24)}… · prev: {ev.prev_hash.slice(0, 16)}…
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
