import type {
  Actor,
  AuditEvent,
  ClassificationResult,
  Draft,
  EvalReport,
  FactSet,
  RegisterEntry,
  Role,
  SourceDocument,
} from './generated';

export interface CaseBundle {
  case_id: string;
  sku?: string | null;
  documents: SourceDocument[];
  facts: FactSet;
  result: ClassificationResult | null;
  drafts: Draft[];
}

export interface CreateCaseRequest {
  text: string;
  filename?: string;
  sku?: string;
}

export interface CreateCaseResponse {
  case_id: string;
}

export interface ApproveCaseRequest {
  expected_result_created_at: string;
  sku: string;
  note?: string;
}

export interface FactOverrideRequest {
  value: unknown;
  note: string;
}

export interface RevertRegisterRequest {
  to_version: number;
  note: string;
}

export interface AuditVerifyResponse {
  ok: boolean;
  first_bad_seq: number | null;
}

export interface ApiAuthContext {
  actor: string;
  role: Role;
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

export type {
  Actor,
  AuditEvent,
  ClassificationResult,
  Draft,
  EvalReport,
  FactSet,
  RegisterEntry,
  Role,
  SourceDocument,
};
