import { useState } from 'react';
import { formatTimestamp } from '../lib/labels';
import { ApiError, type CaseBundle, type Draft, type Role } from '../types/api';

interface DraftsScreenProps {
  bundle: CaseBundle | null;
  role: Role;
  onCreateSupplierEmail: (caseId: string) => Promise<Draft>;
  onCreateRulingRequest: (caseId: string) => Promise<Draft>;
}

export function DraftsScreen({
  bundle,
  role,
  onCreateSupplierEmail,
  onCreateRulingRequest,
}: DraftsScreenProps) {
  const [busyKind, setBusyKind] = useState<'supplier_email' | 'ruling_request' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  if (!bundle) {
    return (
      <section className="folio">
        <h1 className="page-title">Drafts</h1>
        <p className="page-lead">Open or classify a case first to draft supplier emails or CBP ruling requests.</p>
      </section>
    );
  }

  async function handleGenerate(kind: 'supplier_email' | 'ruling_request') {
    if (!bundle) return;
    setError(null);
    setBusyKind(kind);
    try {
      if (kind === 'supplier_email') {
        await onCreateSupplierEmail(bundle.case_id);
      } else {
        await onCreateRulingRequest(bundle.case_id);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError('Could not generate draft.');
      }
    } finally {
      setBusyKind(null);
    }
  }

  async function handleCopy(draft: Draft) {
    const fullText = [
      draft.to ? `To: ${draft.to}` : null,
      draft.subject ? `Subject: ${draft.subject}` : null,
      '',
      draft.body,
    ]
      .filter((line) => line !== null)
      .join('\n');

    try {
      await navigator.clipboard.writeText(fullText);
      setCopiedId(draft.draft_id);
      setTimeout(() => setCopiedId((prev) => (prev === draft.draft_id ? null : prev)), 2000);
    } catch {
      setError('Clipboard access was blocked by the browser. Select the draft text to copy it.');
    }
  }

  return (
    <section aria-labelledby="drafts-heading">
      <div className="page-header">
        <div>
          <h1 id="drafts-heading" className="page-title">
            Drafts for {bundle.sku ?? bundle.case_id}
          </h1>
          <p className="page-lead">
            The system only prepares text for review. Nothing is emailed to suppliers or submitted
            to US Customs automatically.
          </p>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
          <button
            type="button"
            className="btn"
            disabled={busyKind !== null}
            onClick={() => handleGenerate('supplier_email')}
          >
            {busyKind === 'supplier_email' ? 'Drafting…' : 'New supplier email draft'}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={busyKind !== null}
            onClick={() => handleGenerate('ruling_request')}
          >
            {busyKind === 'ruling_request'
              ? 'Drafting…'
              : `New CBP ruling request draft${role !== 'broker' ? ' (broker only)' : ''}`}
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: '16px' }}>
          {error}
        </div>
      )}

      {bundle.drafts.length === 0 ? (
        <div className="folio">
          <p className="field-hint" style={{ margin: 0 }}>
            No drafts yet for this case. Use the buttons above to create a supplier email or CBP
            ruling request draft.
          </p>
        </div>
      ) : (
        bundle.drafts.map((draft) => (
          <article key={draft.draft_id} className="folio" data-testid={`draft-card-${draft.draft_id}`}>
            <div className="draft-notice" data-testid="draft-not-sent-label">
              Not sent. A person must review and send this.
            </div>

            <div className="folio-header">
              <div style={{ minWidth: 0 }}>
                <h2 className="folio-title">
                  {draft.kind === 'supplier_email'
                    ? 'Supplier email draft'
                    : draft.kind === 'ruling_request'
                      ? 'CBP ruling request draft'
                      : 'Entry line draft'}
                </h2>
                <p className="folio-subtitle">
                  Prepared by {draft.created_by.name} ({draft.created_by.role}) ·{' '}
                  {formatTimestamp(draft.created_at)}
                </p>
              </div>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => handleCopy(draft)}
              >
                {copiedId === draft.draft_id ? 'Copied' : 'Copy'}
              </button>
            </div>

            {draft.to && (
              <div style={{ fontSize: '13.5px', marginBottom: '4px' }} className="wrap-anywhere">
                <strong>To:</strong> {draft.to}
              </div>
            )}
            {draft.subject && (
              <div style={{ fontSize: '13.5px', marginBottom: '10px' }} className="wrap-anywhere">
                <strong>Subject:</strong> {draft.subject}
              </div>
            )}

            <pre className="draft-body">{draft.body}</pre>
          </article>
        ))
      )}
    </section>
  );
}
