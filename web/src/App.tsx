import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient, API_BASE, IS_DEMO_MODE } from './api/client';
import { AuditLogScreen } from './components/AuditLogScreen';
import { CaseViewScreen } from './components/CaseViewScreen';
import { DraftsScreen } from './components/DraftsScreen';
import { EvaluationScreen } from './components/EvaluationScreen';
import { NewCaseScreen } from './components/NewCaseScreen';
import { RegisterScreen } from './components/RegisterScreen';
import {
  EMPTY_CASE_BUNDLE,
  ONE_DECISION_BUNDLE,
  WORST_CASE_BUNDLE,
  type BreakUiMode,
} from './mocks/breakUiFixtures';
import type {
  ApiAuthContext,
  AuditEvent,
  CaseBundle,
  EvalReport,
  RegisterEntry,
  Role,
} from './types/api';

type TabId = 'new' | 'case' | 'drafts' | 'register' | 'audit' | 'eval';

const TABS: { id: TabId; label: string }[] = [
  { id: 'new', label: 'New case' },
  { id: 'case', label: 'Case view' },
  { id: 'drafts', label: 'Drafts' },
  { id: 'register', label: 'Register' },
  { id: 'audit', label: 'Audit log' },
  { id: 'eval', label: 'Evaluation' },
];

function readInitialBreakMode(): BreakUiMode {
  if (!import.meta.env.DEV) return 'demo';
  const param = new URLSearchParams(window.location.search).get('data');
  if (param === 'worst' || param === 'empty' || param === 'one' || param === 'demo') {
    return param;
  }
  return 'demo';
}

export function App() {
  const [tab, setTab] = useState<TabId>('new');
  const [role, setRole] = useState<Role>('analyst');
  const [theme, setTheme] = useState<'light' | 'dark'>('light');
  const [breakMode, setBreakMode] = useState<BreakUiMode>(readInitialBreakMode);

  const [activeCaseId, setActiveCaseId] = useState<string>('case_example_1');
  const [caseBundle, setCaseBundle] = useState<CaseBundle | null>(null);
  const [registerEntries, setRegisterEntries] = useState<RegisterEntry[]>([]);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const [auditFilterByCase, setAuditFilterByCase] = useState(false);
  const [evalReports, setEvalReports] = useState<EvalReport[]>([]);

  const [classifying, setClassifying] = useState(false);
  const [classifyError, setClassifyError] = useState<string | null>(null);

  const auth: ApiAuthContext = useMemo(
    () => ({
      actor: role === 'broker' ? 'demo-broker' : 'demo-analyst',
      role,
    }),
    [role]
  );

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const refreshCase = useCallback(
    async (caseId: string) => {
      try {
        const data = await apiClient.getCase(caseId, auth);
        setCaseBundle(data);
      } catch {
        setCaseBundle(null);
      }
    },
    [auth]
  );

  const refreshRegister = useCallback(async () => {
    try {
      const rows = await apiClient.getRegister(auth);
      setRegisterEntries(rows);
    } catch {
      setRegisterEntries([]);
    }
  }, [auth]);

  const refreshAudit = useCallback(async () => {
    try {
      const rows = await apiClient.getAudit(auth, auditFilterByCase ? activeCaseId : undefined);
      setAuditEvents(rows);
    } catch {
      setAuditEvents([]);
    }
  }, [auth, auditFilterByCase, activeCaseId]);

  const refreshEval = useCallback(async () => {
    try {
      const rows = await apiClient.getEvalLatest(auth);
      setEvalReports(rows);
    } catch {
      setEvalReports([]);
    }
  }, [auth]);

  useEffect(() => {
    refreshCase(activeCaseId);
  }, [activeCaseId, refreshCase]);

  useEffect(() => {
    if (tab === 'register') refreshRegister();
    if (tab === 'audit') refreshAudit();
    if (tab === 'eval') refreshEval();
  }, [tab, refreshRegister, refreshAudit, refreshEval]);

  function handleBreakModeChange(next: BreakUiMode) {
    setBreakMode(next);
    const url = new URL(window.location.href);
    if (next === 'demo') {
      url.searchParams.delete('data');
    } else {
      url.searchParams.set('data', next);
    }
    window.history.replaceState({}, '', url.toString());
  }

  const displayedCaseBundle = useMemo<CaseBundle | null>(() => {
    if (import.meta.env.DEV && breakMode !== 'demo') {
      if (breakMode === 'worst') return WORST_CASE_BUNDLE;
      if (breakMode === 'empty') return EMPTY_CASE_BUNDLE;
      if (breakMode === 'one') return ONE_DECISION_BUNDLE;
    }
    return caseBundle;
  }, [breakMode, caseBundle]);

  async function handleClassify(input: { text: string; filename?: string; sku?: string }) {
    setClassifyError(null);
    setClassifying(true);
    try {
      const created = await apiClient.createCase(input, auth);
      await apiClient.classifyCase(created.case_id, auth);
      setActiveCaseId(created.case_id);
      await refreshCase(created.case_id);
      if (import.meta.env.DEV && breakMode !== 'demo') {
        handleBreakModeChange('demo');
      }
      setTab('case');
    } catch (err) {
      setClassifyError(err instanceof Error ? err.message : 'Classification failed.');
    } finally {
      setClassifying(false);
    }
  }

  async function handleReclassify(caseId: string) {
    await apiClient.classifyCase(caseId, auth);
    await Promise.all([refreshCase(caseId), refreshAudit()]);
  }

  async function handleApprove(caseId: string, sku: string, note?: string) {
    const expected = displayedCaseBundle?.result?.created_at;
    if (!expected) throw new Error('Refresh the case and classify again before approving.');
    const entry = await apiClient.approveCase(caseId, { sku, note, expected_result_created_at: expected }, auth);
    await Promise.all([refreshCase(caseId), refreshRegister(), refreshAudit()]);
    return entry;
  }

  async function handleOverrideFact(caseId: string, factName: string, value: unknown, note: string) {
    await apiClient.overrideFact(caseId, factName, { value, note }, auth);
    await Promise.all([refreshCase(caseId), refreshAudit()]);
  }

  async function handleCreateSupplierEmail(caseId: string) {
    const draft = await apiClient.createSupplierEmailDraft(caseId, auth);
    await Promise.all([refreshCase(caseId), refreshAudit()]);
    return draft;
  }

  async function handleCreateRulingRequest(caseId: string) {
    const draft = await apiClient.createRulingRequestDraft(caseId, auth);
    await Promise.all([refreshCase(caseId), refreshAudit()]);
    return draft;
  }

  const handleLoadHistory = useCallback(
    (sku: string) => apiClient.getRegisterHistory(sku, auth),
    [auth]
  );

  async function handleRevert(sku: string, toVersion: number, note: string) {
    const entry = await apiClient.revertRegister(sku, { to_version: toVersion, note }, auth);
    await Promise.all([refreshRegister(), refreshAudit()]);
    return entry;
  }

  return (
    <div className="app-shell">
      {IS_DEMO_MODE && (
        <div className="demo-ribbon" data-testid="demo-mode-banner">
          <span>
            <strong>Demo mode (mock fixtures):</strong> Simulated extraction. Use the four examples
            to explore the workflow; this hosted version cannot classify arbitrary products.
            Changes stay in browser memory. Demo corrections are not validated against the server's fact rules.
          </span>
          <span><a href="/judge-guide.html">Judge guide &amp; recorded demo</a> · No account or API key needed. Reload to reset your session.</span>
        </div>
      )}

      {!IS_DEMO_MODE && (
        <div className="demo-ribbon">
          <span>
            <strong>Connected API:</strong> <code className="mono">{API_BASE}</code>
          </span>
        </div>
      )}

      <header className="top-header">
        <div className="top-header-inner">
          <div className="brand-lockup">
            <h1 className="brand-title">Tariff Trail</h1>
            <span className="brand-subtitle">US import tariff workbench</span>
          </div>

          <div className="header-controls">
            <div className="role-switcher" role="group" aria-label="Demo role switcher">
              <span className="role-switcher-label">Role:</span>
              <button
                type="button"
                className="role-btn"
                data-testid="role-analyst"
                aria-pressed={role === 'analyst'}
                onClick={() => setRole('analyst')}
              >
                Analyst
              </button>
              <button
                type="button"
                className="role-btn"
                data-testid="role-broker"
                aria-pressed={role === 'broker'}
                onClick={() => setRole('broker')}
              >
                Broker
              </button>
            </div>

            <button
              type="button"
              className="btn btn-sm"
              data-testid="theme-toggle"
              aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
              onClick={() => setTheme((prev) => (prev === 'light' ? 'dark' : 'light'))}
            >
              {theme === 'light' ? 'Dark mode' : 'Light mode'}
            </button>
          </div>
        </div>

        <nav className="nav-bar" aria-label="Primary screens">
          <div className="nav-bar-inner">
            {TABS.map((item) => (
              <button
                key={item.id}
                type="button"
                className="nav-tab"
                data-testid={`nav-${item.id}`}
                aria-current={tab === item.id ? 'page' : undefined}
                onClick={() => setTab(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
        </nav>
      </header>

      <main className="main-content">
        {tab === 'new' && (
          <NewCaseScreen
            onClassify={handleClassify}
            isSubmitting={classifying}
            error={classifyError}
          />
        )}

        {tab === 'case' && (
          <CaseViewScreen
            bundle={displayedCaseBundle}
            role={role}
            onRefresh={refreshCase}
            onReclassify={handleReclassify}
            onApprove={handleApprove}
            onOverrideFact={handleOverrideFact}
            onNavigate={(next) => setTab(next)}
          />
        )}

        {tab === 'drafts' && (
          <DraftsScreen
            bundle={displayedCaseBundle}
            role={role}
            onCreateSupplierEmail={handleCreateSupplierEmail}
            onCreateRulingRequest={handleCreateRulingRequest}
          />
        )}

        {tab === 'register' && (
          <RegisterScreen
            entries={registerEntries}
            role={role}
            onLoadHistory={handleLoadHistory}
            onRevert={handleRevert}
            onOpenCase={(caseId) => {
              setActiveCaseId(caseId);
              setTab('case');
            }}
          />
        )}

        {tab === 'audit' && (
          <AuditLogScreen
            events={auditEvents}
            activeCaseId={activeCaseId}
            filterByCase={auditFilterByCase}
            onToggleFilter={(byCase) => setAuditFilterByCase(byCase)}
            onVerify={() => apiClient.verifyAudit(auth)}
          />
        )}

        {tab === 'eval' && (
          <EvaluationScreen reports={evalReports} isDemoMode={IS_DEMO_MODE} />
        )}
      </main>

      {import.meta.env.DEV && tab === 'case' && (
        <div
          className="breakui-bar"
          role="group"
          aria-label="Development stress-test data switcher"
          data-testid="breakui-toggle"
        >
          {(
            [
              ['demo', 'Demo data'],
              ['worst', 'Worst case'],
              ['empty', 'Empty'],
              ['one', 'One'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              className="breakui-btn"
              aria-pressed={breakMode === id}
              data-testid={`breakui-${id}`}
              onClick={() => handleBreakModeChange(id)}
            >
              {label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
export default App;
