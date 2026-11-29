import { mockStore } from '../mocks/mockStore';
import {
  ApiError,
  type ApiAuthContext,
  type ApproveCaseRequest,
  type AuditEvent,
  type AuditVerifyResponse,
  type CaseBundle,
  type ClassificationResult,
  type CreateCaseFromFileRequest,
  type CreateCaseFromUrlRequest,
  type CreateCaseIngestResponse,
  type CreateCaseRequest,
  type CreateCaseResponse,
  type Draft,
  type EvalReport,
  type FactOverrideRequest,
  type FactSet,
  type RegisterEntry,
  type RevertRegisterRequest,
} from '../types/api';

const rawBase = (import.meta.env.VITE_API_BASE as string | undefined)?.trim() ?? '';
export const API_BASE = rawBase.replace(/\/+$/, '');
export const IS_DEMO_MODE = API_BASE.length === 0;

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: string | Array<{ msg?: string }> };
    if (typeof body?.detail === 'string' && body.detail.trim()) {
      return body.detail;
    }
    if (Array.isArray(body?.detail) && body.detail.length > 0) {
      const joined = body.detail
        .map((item) => item?.msg)
        .filter((msg): msg is string => typeof msg === 'string' && msg.trim().length > 0)
        .join('; ');
      if (joined) return joined;
    }
  } catch {
    // Keep fallback if response is not JSON
  }
  return fallback;
}

async function requestJson<T>(
  path: string,
  auth: ApiAuthContext,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      'X-Actor': auth.actor,
      'X-Role': auth.role,
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    const detail = await parseErrorDetail(res, `Request failed with status ${res.status}.`);
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export const apiClient = {
  async createCase(
    req: CreateCaseRequest,
    auth: ApiAuthContext
  ): Promise<CreateCaseResponse | CreateCaseIngestResponse> {
    if (req.ingestionMode === 'file') {
      return this.createCaseFromFile(
        {
          filename: req.filename ?? 'upload',
          content_base64: req.content_base64 ?? '',
          sku: req.sku,
        },
        auth
      );
    }
    if (req.ingestionMode === 'url') {
      return this.createCaseFromUrl(
        {
          url: req.url ?? '',
          sku: req.sku,
        },
        auth
      );
    }
    const payload: { text: string; filename?: string; sku?: string } = {
      text: req.text,
      ...(req.filename !== undefined ? { filename: req.filename } : {}),
      ...(req.sku !== undefined ? { sku: req.sku } : {}),
    };
    if (IS_DEMO_MODE) return mockStore.createCase(payload, auth);
    return requestJson<CreateCaseResponse>('/cases', auth, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async createCaseFromFile(
    req: CreateCaseFromFileRequest,
    auth: ApiAuthContext
  ): Promise<CreateCaseIngestResponse> {
    if (IS_DEMO_MODE) return mockStore.createCaseFromFile(req, auth);
    return requestJson<CreateCaseIngestResponse>('/cases/file', auth, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  },

  async createCaseFromUrl(
    req: CreateCaseFromUrlRequest,
    auth: ApiAuthContext
  ): Promise<CreateCaseIngestResponse> {
    if (IS_DEMO_MODE) return mockStore.createCaseFromUrl(req, auth);
    return requestJson<CreateCaseIngestResponse>('/cases/url', auth, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  },

  async fetchOriginal(caseId: string, docId: string, auth: ApiAuthContext): Promise<Blob> {
    if (IS_DEMO_MODE) return mockStore.fetchOriginal(caseId, docId);
    const res = await fetch(
      `${API_BASE}/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(docId)}/original`,
      {
        method: 'GET',
        headers: {
          'X-Actor': auth.actor,
          'X-Role': auth.role,
        },
      }
    );
    if (!res.ok) {
      const detail = await parseErrorDetail(
        res,
        `Could not load the original file (status ${res.status}).`
      );
      throw new ApiError(res.status, detail);
    }
    return await res.blob();
  },

  async classifyCase(caseId: string, auth: ApiAuthContext): Promise<ClassificationResult> {
    if (IS_DEMO_MODE) return mockStore.classifyCase(caseId, auth);
    return requestJson<ClassificationResult>(`/cases/${encodeURIComponent(caseId)}/classify`, auth, {
      method: 'POST',
    });
  },

  async getCase(caseId: string, auth: ApiAuthContext): Promise<CaseBundle> {
    if (IS_DEMO_MODE) return mockStore.getCase(caseId);
    const data = await requestJson<Omit<CaseBundle, 'case_id'>>(
      `/cases/${encodeURIComponent(caseId)}`,
      auth
    );
    return { ...data, case_id: caseId };
  },

  async overrideFact(
    caseId: string,
    factName: string,
    req: FactOverrideRequest,
    auth: ApiAuthContext
  ): Promise<FactSet> {
    if (IS_DEMO_MODE) return mockStore.overrideFact(caseId, factName, req, auth);
    return requestJson<FactSet>(
      `/cases/${encodeURIComponent(caseId)}/facts/${encodeURIComponent(factName)}`,
      auth,
      {
        method: 'POST',
        body: JSON.stringify(req),
      }
    );
  },

  async approveCase(
    caseId: string,
    req: ApproveCaseRequest,
    auth: ApiAuthContext
  ): Promise<RegisterEntry> {
    if (IS_DEMO_MODE) return mockStore.approveCase(caseId, req, auth);
    return requestJson<RegisterEntry>(`/cases/${encodeURIComponent(caseId)}/approve`, auth, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  },

  async createSupplierEmailDraft(caseId: string, auth: ApiAuthContext): Promise<Draft> {
    if (IS_DEMO_MODE) return mockStore.createDraft(caseId, 'supplier_email', auth);
    return requestJson<Draft>(
      `/cases/${encodeURIComponent(caseId)}/drafts/supplier-email`,
      auth,
      { method: 'POST' }
    );
  },

  async createRulingRequestDraft(caseId: string, auth: ApiAuthContext): Promise<Draft> {
    if (IS_DEMO_MODE) return mockStore.createDraft(caseId, 'ruling_request', auth);
    return requestJson<Draft>(
      `/cases/${encodeURIComponent(caseId)}/drafts/ruling-request`,
      auth,
      { method: 'POST' }
    );
  },

  async getRegister(auth: ApiAuthContext): Promise<RegisterEntry[]> {
    if (IS_DEMO_MODE) return mockStore.getRegister();
    return requestJson<RegisterEntry[]>('/register', auth);
  },

  async getRegisterHistory(sku: string, auth: ApiAuthContext): Promise<RegisterEntry[]> {
    if (IS_DEMO_MODE) return mockStore.getRegisterHistory(sku);
    return requestJson<RegisterEntry[]>(`/register/${encodeURIComponent(sku)}/history`, auth);
  },

  async revertRegister(
    sku: string,
    req: RevertRegisterRequest,
    auth: ApiAuthContext
  ): Promise<RegisterEntry> {
    if (IS_DEMO_MODE) return mockStore.revertRegister(sku, req, auth);
    return requestJson<RegisterEntry>(`/register/${encodeURIComponent(sku)}/revert`, auth, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  },

  async getAudit(auth: ApiAuthContext, caseId?: string): Promise<AuditEvent[]> {
    if (IS_DEMO_MODE) return mockStore.getAudit(caseId);
    const query = caseId ? `?case_id=${encodeURIComponent(caseId)}` : '';
    return requestJson<AuditEvent[]>(`/audit${query}`, auth);
  },

  async verifyAudit(auth: ApiAuthContext): Promise<AuditVerifyResponse> {
    if (IS_DEMO_MODE) return mockStore.verifyAudit();
    return requestJson<AuditVerifyResponse>('/audit/verify', auth);
  },

  async getEvalLatest(auth: ApiAuthContext): Promise<EvalReport[]> {
    if (IS_DEMO_MODE) return mockStore.getEvalLatest();
    return requestJson<EvalReport[]>('/eval/latest', auth);
  },
};
