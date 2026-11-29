import type { DecisionStatus, Gate, Method, Role } from '../types/generated';

export interface GateCopy {
  label: string;
  summary: string;
  tone: 'seal' | 'warn' | 'info' | 'danger';
}

export const GATE_COPY: Record<Gate, GateCopy> = {
  ready_for_approval: {
    label: 'Ready for broker approval',
    summary: 'Every decision met its confidence threshold. A licensed broker can approve and save this code.',
    tone: 'seal',
  },
  needs_broker_review: {
    label: 'Needs broker review',
    summary: 'One or more decisions have low confidence, a conflict, or high duty at stake. A broker must review before approving.',
    tone: 'warn',
  },
  needs_supplier_info: {
    label: 'Waiting for supplier information',
    summary: 'Required product facts are missing from the supplier document. Request clarification before classifying.',
    tone: 'info',
  },
  out_of_scope: {
    label: 'Outside what this system covers',
    summary: 'This product falls outside the covered tariff chapters. A licensed customs broker must classify it manually.',
    tone: 'danger',
  },
};

export const METHOD_LABELS: Record<Method, { label: string; explanation: string }> = {
  rule: {
    label: 'Rule',
    explanation: 'Fixed logic from US tariff law or table lookup',
  },
  model: {
    label: 'Model',
    explanation: 'Trained scoring model with a probability estimate',
  },
  llm: {
    label: 'AI reading',
    explanation: 'Language model reading supplier wording',
  },
  human: {
    label: 'Person',
    explanation: 'Entered or confirmed by a person',
  },
};

export const DECISION_STATUS_LABELS: Record<DecisionStatus, string> = {
  decided: 'Decided',
  needs_info: 'Needs information',
  conflict: 'Conflict found',
  out_of_scope: 'Outside scope',
  skipped: 'Skipped',
};

export const ROLE_LABELS: Record<Role, { label: string; summary: string }> = {
  analyst: {
    label: 'Analyst',
    summary: 'Can classify, edit facts, and draft supplier emails. Cannot approve or revert.',
  },
  broker: {
    label: 'Broker',
    summary: 'Licensed approver. Can approve codes, draft ruling requests, and revert versions.',
  },
  admin: {
    label: 'Admin',
    summary: 'Manages users and tariff table editions.',
  },
  system: {
    label: 'System',
    summary: 'Automated software process. May only draft.',
  },
};

const NODE_QUESTIONS: Record<string, string> = {
  scope: 'Which tariff chapter covers this garment?',
  garment_heading: 'What is the 4-digit garment heading?',
  wearer: 'Who is this garment made for (men/boys or women/girls)?',
  fibre: 'Which textile fibre controls classification by weight?',
  subheading: 'Which six-digit subheading applies?',
  statistical_line: 'Which 10-digit US import tariff code applies?',
  knit_or_woven: 'Is the main fabric knitted or woven?',
  upper_material: 'What material makes up the outer surface of the upper?',
  sole_material: 'What material makes up the outer sole?',
};

export function questionForNode(nodeId: string): string {
  if (NODE_QUESTIONS[nodeId]) return NODE_QUESTIONS[nodeId];
  const cleaned = nodeId.replace(/[_-]+/g, ' ').trim();
  if (!cleaned) return 'Classification step';
  return cleaned.charAt(0).toUpperCase() + cleaned.slice(1) + '?';
}

const FACT_LABELS: Record<string, string> = {
  fabric_construction: 'Fabric construction',
  fibre_composition: 'Fibre composition',
  garment_category: 'Garment type',
  intended_wearer: 'Intended wearer',
  front_closure: 'Front closure direction',
  features: 'Construction features',
  fabric_weight_gsm: 'Fabric weight',
  garment_size_range: 'Size range',
  country_of_origin: 'Country of origin',
  declared_value_usd: 'Declared customs value',
};

export function labelForFact(name: string): string {
  if (FACT_LABELS[name]) return FACT_LABELS[name];
  const cleaned = name.replace(/[_-]+/g, ' ').trim();
  if (!cleaned) return 'Fact';
  return cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
}

export function formatFactValue(value: unknown, unit?: string | null): string {
  if (value === null || value === undefined) return 'Not stated';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return 'Not stated';
    const formatted = new Intl.NumberFormat('en-US', {
      maximumFractionDigits: 2,
    }).format(value);
    if (unit === 'USD') return formatUsd(value);
    return unit ? `${formatted} ${unit}` : formatted;
  }
  if (Array.isArray(value)) {
    if (value.length === 0) return 'None listed';
    return value.map((item) => String(item).replace(/_/g, ' ')).join(', ');
  }
  if (typeof value === 'object') {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) return 'Not stated';
    return entries
      .map(([k, v]) => {
        const num = typeof v === 'number' && Number.isFinite(v) ? `${formatDecimal(v)}%` : String(v);
        return `${k}: ${num}`;
      })
      .join(', ');
  }
  const text = String(value).trim();
  return text.length > 0 ? text : 'Not stated';
}

export function formatDecimal(val: number): string {
  if (!Number.isFinite(val)) return '—';
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 }).format(val);
}

export function formatUsd(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) return '—';
  const maxFrac = Math.abs(amount) < 10 ? 4 : 2;
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: maxFrac,
  }).format(amount);
}

export function formatPercent(ratio: number | null | undefined): string {
  if (ratio === null || ratio === undefined || !Number.isFinite(ratio)) return '—';
  const clamped = Math.max(0, Math.min(1, ratio));
  return new Intl.NumberFormat('en-US', {
    style: 'percent',
    maximumFractionDigits: 0,
  }).format(clamped);
}

export function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime()) || d.getUTCFullYear() <= 1971) return '—';
  return new Intl.DateTimeFormat('en-US', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(d);
}

const pluralRules = new Intl.PluralRules('en-US');

export function pluralize(count: number, singular: string, plural?: string): string {
  const safeCount = Number.isFinite(count) ? count : 0;
  const formatted = new Intl.NumberFormat('en-US').format(safeCount);
  const word = pluralRules.select(safeCount) === 'one' ? singular : plural ?? `${singular}s`;
  return `${formatted} ${word}`;
}
