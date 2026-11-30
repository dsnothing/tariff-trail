import { useEffect, useState, type FormEvent } from 'react';
import { formatTimestamp, pluralize } from '../lib/labels';
import { ApiError, type RegisterEntry, type Role } from '../types/api';

interface RegisterScreenProps {
  entries: RegisterEntry[];
  role: Role;
  onLoadHistory: (sku: string) => Promise<RegisterEntry[]>;
  onRevert: (sku: string, toVersion: number, note: string) => Promise<RegisterEntry>;
  onOpenCase: (caseId: string) => void;
}

export function RegisterScreen({
  entries,
  role,
  onLoadHistory,
  onRevert,
  onOpenCase,
}: RegisterScreenProps) {
  const [selectedSku, setSelectedSku] = useState<string | null>(entries[0]?.sku ?? null);
  const [history, setHistory] = useState<RegisterEntry[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [revertTarget, setRevertTarget] = useState<RegisterEntry | null>(null);
  const [revertNote, setRevertNote] = useState('');
  const [revertBusy, setRevertBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedSku && entries.length > 0) {
      setSelectedSku(entries[0].sku);
    }
  }, [entries, selectedSku]);

  useEffect(() => {
    if (!selectedSku) {
      setHistory([]);
      return;
    }
    let cancelled = false;
    setLoadingHistory(true);
    setError(null);
    onLoadHistory(selectedSku)
      .then((rows) => {
        if (!cancelled) setHistory(rows);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Could not load version history.');
      })
      .finally(() => {
        if (!cancelled) setLoadingHistory(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedSku, entries, onLoadHistory]);

  useEffect(() => {
    if (!revertTarget) return;
    const input = document.getElementById('revert-note-input');
    input?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !revertBusy) {
        setRevertTarget(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [revertTarget, revertBusy]);

  async function handleConfirmRevert(e: FormEvent) {
    e.preventDefault();
    if (!revertTarget || !revertNote.trim()) return;
    setError(null);
    setSuccessMsg(null);
    setRevertBusy(true);
    try {
      const updated = await onRevert(revertTarget.sku, revertTarget.version, revertNote.trim());
      setSuccessMsg(
        `Reverted ${updated.sku} to version ${revertTarget.version} (${updated.hts_code}), recorded as new version ${updated.version}.`
      );
      setRevertTarget(null);
      setRevertNote('');
      const refreshed = await onLoadHistory(updated.sku);
      setHistory(refreshed);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError('Could not revert this register entry.');
      }
      setRevertTarget(null);
    } finally {
      setRevertBusy(false);
    }
  }

  return (
    <section aria-labelledby="register-heading">
      <div className="page-header">
        <div>
          <h1 id="register-heading" className="page-title">
            Approved tariff register
          </h1>
          <p className="page-lead">
            Every approved SKU code is versioned. A licensed broker can inspect previous versions
            and revert to an earlier code with a required reason note.
          </p>
        </div>
        <span className="badge badge-neutral">{pluralize(entries.length, 'SKU')}</span>
      </div>

      {error && (
        <div className="alert alert-danger" role="alert" style={{ marginBottom: '14px' }}>
          {error}
        </div>
      )}
      {successMsg && (
        <div className="alert alert-seal" role="status" style={{ marginBottom: '14px' }} data-testid="revert-success">
          {successMsg}
        </div>
      )}

      <div className="folio">
        <div className="folio-header">
          <div>
            <h2 className="folio-title">Active SKU codes</h2>
            <p className="folio-subtitle">Select a SKU row to inspect all versions.</p>
          </div>
        </div>

        {entries.length === 0 ? (
          <p className="field-hint" style={{ margin: 0 }}>
            No approved tariff codes in the register yet. Approve a classified case as a Broker to
            add the first entry.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Active HTS code</th>
                  <th>Version</th>
                  <th>Approved by</th>
                  <th>Approved at</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr
                    key={`${entry.sku}-v${entry.version}`}
                    style={
                      selectedSku === entry.sku
                        ? { backgroundColor: 'var(--brand-soft)' }
                        : undefined
                    }
                  >
                    <td className="mono wrap-anywhere" style={{ fontWeight: 600 }}>
                      {entry.sku}
                    </td>
                    <td className="mono">{entry.hts_code}</td>
                    <td className="tabular">v{entry.version}</td>
                    <td>
                      {entry.approved_by.name} ({entry.approved_by.role})
                    </td>
                    <td>{formatTimestamp(entry.approved_at)}</td>
                    <td>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => setSelectedSku(entry.sku)}
                        >
                          {selectedSku === entry.sku ? 'Viewing history' : 'View versions'}
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => onOpenCase(entry.case_id)}
                        >
                          Open case
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedSku && (
        <div className="folio" data-testid="register-history-panel">
          <div className="folio-header">
            <div>
              <h2 className="folio-title">
                Version history for <span className="mono">{selectedSku}</span>
              </h2>
              <p className="folio-subtitle">
                {role === 'broker'
                  ? 'You are signed in as a Broker and may revert to any previous version.'
                  : 'Switch the role switcher to Broker to revert to an earlier version.'}
              </p>
            </div>
            <span className="badge badge-neutral">
              {pluralize(history.length, 'version')}
            </span>
          </div>

          {loadingHistory ? (
            <p className="field-hint">Loading versions…</p>
          ) : history.length === 0 ? (
            <p className="field-hint">No versions found for this SKU.</p>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Version</th>
                    <th>Status</th>
                    <th>HTS code</th>
                    <th>Approved by</th>
                    <th>Note</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((item) => (
                    <tr key={`${item.sku}-v${item.version}`}>
                      <td className="tabular" style={{ fontWeight: 600 }}>
                        v{item.version}
                      </td>
                      <td>
                        <span
                          className={`badge ${
                            item.status === 'active'
                              ? 'badge-seal'
                              : item.status === 'reverted'
                                ? 'badge-warn'
                                : 'badge-neutral'
                          }`}
                        >
                          {item.status}
                        </span>
                      </td>
                      <td className="mono">{item.hts_code}</td>
                      <td>
                        {item.approved_by.name} · {formatTimestamp(item.approved_at)}
                      </td>
                      <td className="wrap-anywhere">{item.note ?? '—'}</td>
                      <td>
                        {item.status !== 'active' ? (
                          <button
                            type="button"
                            className="btn btn-sm"
                            disabled={role !== 'broker'}
                            data-testid={`revert-v${item.version}`}
                            onClick={() => {
                              setRevertTarget(item);
                              setRevertNote('');
                              setError(null);
                            }}
                          >
                            Revert to this version
                          </button>
                        ) : (
                          <span className="field-hint">Current active</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Confirmation dialog for revert */}
      {revertTarget && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="revert-modal-title"
        >
          <form className="modal-card" onSubmit={handleConfirmRevert}>
            <h2 id="revert-modal-title" className="folio-title" style={{ fontSize: '18px' }}>
              Confirm revert for {revertTarget.sku}
            </h2>
            <p className="folio-subtitle" style={{ marginTop: '6px' }}>
              This will restore HTS code <span className="mono">{revertTarget.hts_code}</span> from{' '}
              <strong>version {revertTarget.version}</strong> as a new active version and record the
              change in the audit log.
            </p>

            <div className="field-group" style={{ marginTop: '14px' }}>
              <label htmlFor="revert-note-input" className="field-label">
                Required reason note
              </label>
              <textarea
                id="revert-note-input"
                className="textarea"
                style={{ minHeight: '90px' }}
                required
                value={revertNote}
                onChange={(e) => setRevertNote(e.target.value)}
                placeholder="Explain why you are reverting to this earlier version..."
              />
            </div>

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px' }}>
              <button
                type="button"
                className="btn"
                onClick={() => setRevertTarget(null)}
                disabled={revertBusy}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                data-testid="confirm-revert-button"
                disabled={revertBusy || !revertNote.trim()}
              >
                {revertBusy ? 'Reverting…' : 'Confirm revert'}
              </button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
