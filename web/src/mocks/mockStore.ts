import exampleClassification from './fixtures/example_classification_result.json';
import exampleFacts from './fixtures/example_fact_set.json';
import exampleRegisterEntry from './fixtures/example_register_entry.json';
import exampleDocument from './fixtures/example_source_document.json';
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
  type SourceDocument,
} from '../types/api';

const DEMO_INGEST_UNSUPPORTED =
  'Demo mode cannot read PDFs, photos or web pages. Start the API to use this.';
const MAX_UPLOAD_BYTES = 8 * 1024 * 1024;

function decodeBase64Bytes(base64: string): Uint8Array {
  const normalized = base64.replace(/\s+/g, '');
  if (!normalized) return new Uint8Array(0);
  const binary = atob(normalized);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function isNonTextBinaryMagic(bytes: Uint8Array): boolean {
  // PDF: %PDF-
  if (
    bytes.length >= 5 &&
    bytes[0] === 0x25 &&
    bytes[1] === 0x50 &&
    bytes[2] === 0x44 &&
    bytes[3] === 0x46 &&
    bytes[4] === 0x2d
  ) {
    return true;
  }
  // PNG: 89 50 4E 47
  if (
    bytes.length >= 4 &&
    bytes[0] === 0x89 &&
    bytes[1] === 0x50 &&
    bytes[2] === 0x4e &&
    bytes[3] === 0x47
  ) {
    return true;
  }
  // JPEG: FF D8 FF
  if (bytes.length >= 3 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) {
    return true;
  }
  // WEBP: RIFF....WEBP
  if (
    bytes.length >= 12 &&
    bytes[0] === 0x52 &&
    bytes[1] === 0x49 &&
    bytes[2] === 0x46 &&
    bytes[3] === 0x46 &&
    bytes[8] === 0x57 &&
    bytes[9] === 0x45 &&
    bytes[10] === 0x42 &&
    bytes[11] === 0x50
  ) {
    return true;
  }
  return false;
}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

/** Deterministic lightweight hash for mock audit chain verification. */
function mockHash(input: string): string {
  let h1 = 0xdeadbeef ^ input.length;
  let h2 = 0x41c6ce57 ^ input.length;
  for (let i = 0; i < input.length; i += 1) {
    const ch = input.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  const part1 = (h2 >>> 0).toString(16).padStart(8, '0');
  const part2 = (h1 >>> 0).toString(16).padStart(8, '0');
  return `${part1}${part2}${part1}${part2}${part1}${part2}${part1}${part2}`;
}

function computeEventHash(ev: Omit<AuditEvent, 'hash'>): string {
  return mockHash(
    JSON.stringify({
      seq: ev.seq,
      ts: ev.ts,
      actor: ev.actor,
      event_type: ev.event_type,
      case_id: ev.case_id ?? null,
      details: ev.details ?? {},
      prev_hash: ev.prev_hash,
    })
  );
}

const INJECTION_PATTERN =
  /(ignore (all |previous )?instructions|assign \d{4}\.\d{2}\.\d{4}|duty[- ]?free|override (rules|tariff)|system prompt)[^.\n]*\.?/gi;

function findSuspiciousSpans(docId: string, text: string) {
  const spans: { doc_id: string; start: number; end: number; quote: string }[] = [];
  let match: RegExpExecArray | null;
  INJECTION_PATTERN.lastIndex = 0;
  while ((match = INJECTION_PATTERN.exec(text)) !== null) {
    spans.push({
      doc_id: docId,
      start: match.index,
      end: match.index + match[0].length,
      quote: match[0],
    });
  }
  return spans;
}

class MockTariffTrailStore {
  private cases = new Map<string, CaseBundle>();
  private register = new Map<string, RegisterEntry[]>();
  private audit: AuditEvent[] = [];
  private caseCounter = 2;
  private draftCounter = 2;

  constructor() {
    this.seed();
  }

  private seed() {
    const doc = clone(exampleDocument) as SourceDocument;
    const facts = clone(exampleFacts) as FactSet;
    const result = clone(exampleClassification) as ClassificationResult;
    const regEntry = clone(exampleRegisterEntry) as RegisterEntry;

    const initialDraft: Draft = {
      draft_id: 'draft_1',
      kind: 'supplier_email',
      case_id: result.case_id,
      to: 'specs@supplier.example.com',
      subject: 'Confirmation of cotton jersey construction — Style TS-204',
      body: [
        'Hello,',
        '',
        'Before we finalize the US import tariff code for Style TS-204 (Men\'s crew neck tee, 100% cotton single jersey, 180 gsm), please confirm:',
        '1. That the fabric is 100% cotton by weight with no elastane or polyester blend.',
        '2. That the garment has no pockets below the waist and no drawstring at the bottom hem.',
        '',
        'Thank you,',
        'Customs Compliance Team',
      ].join('\n'),
      created_by: { name: 'demo-analyst', role: 'analyst' },
      created_at: '2026-11-29T07:05:00Z',
      sent: false,
    };

    this.cases.set(result.case_id, {
      case_id: result.case_id,
      sku: 'TS-204',
      documents: [doc],
      facts,
      result,
      drafts: [initialDraft],
    });

    // Seed register with example_register_entry (version 1) for TS-204
    this.register.set(regEntry.sku, [regEntry]);

    // Seed initial hash-chained audit events
    this.appendAudit(
      { name: 'system', role: 'system' },
      'facts_extracted',
      result.case_id,
      { doc_id: doc.doc_id, fact_count: Object.keys(facts.facts ?? {}).length },
      '2026-11-29T07:00:01Z'
    );
    this.appendAudit(
      { name: 'system', role: 'system' },
      'decision_made',
      result.case_id,
      { hts_code: result.hts_code, gate: result.gate, overall_confidence: result.overall_confidence },
      '2026-11-29T07:00:02Z'
    );
    this.appendAudit(
      regEntry.approved_by,
      'register_approve',
      result.case_id,
      { sku: regEntry.sku, version: regEntry.version, hts_code: regEntry.hts_code },
      regEntry.approved_at
    );
  }

  private appendAudit(
    actor: AuditEvent['actor'],
    event_type: string,
    case_id: string | null,
    details: Record<string, unknown>,
    tsOverride?: string
  ): AuditEvent {
    const seq = this.audit.length;
    const prev_hash = seq === 0 ? '0'.repeat(64) : this.audit[seq - 1].hash;
    const base: Omit<AuditEvent, 'hash'> = {
      seq,
      ts: tsOverride ?? new Date().toISOString(),
      actor,
      event_type,
      case_id,
      details,
      prev_hash,
    };
    const event: AuditEvent = {
      ...base,
      hash: computeEventHash(base),
    };
    this.audit.push(event);
    return event;
  }

  createCase(req: CreateCaseRequest, auth: ApiAuthContext): CreateCaseResponse {
    if (auth.role !== 'analyst' && auth.role !== 'broker') {
      this.appendAudit(
        { name: auth.actor, role: auth.role },
        'action_denied',
        null,
        { action: 'create_case', reason: 'Only an analyst or broker can create a case.' }
      );
      throw new ApiError(403, 'Only an analyst or broker can create a case.');
    }

    const caseId = `case_demo_${this.caseCounter++}`;
    const docId = `doc_${caseId}`;
    const cleanText = req.text.trim();
    const doc: SourceDocument = {
      doc_id: docId,
      kind: 'supplier_spec',
      filename: req.filename?.trim() || `${req.sku?.trim() || caseId}_spec.txt`,
      sha256: mockHash(cleanText),
      received_at: new Date().toISOString(),
      text: cleanText,
      trusted: false,
      origin: req.filename?.trim() ? 'uploaded_text' : 'pasted_text',
    };

    const emptyFacts: FactSet = {
      case_id: caseId,
      facts: {},
      conflicts: [],
      missing: [],
      suspicious_instructions: findSuspiciousSpans(docId, cleanText),
    };

    this.cases.set(caseId, {
      case_id: caseId,
      sku: req.sku?.trim() || null,
      documents: [doc],
      facts: emptyFacts,
      result: null,
      drafts: [],
    });

    this.appendAudit(
      { name: auth.actor, role: auth.role },
      'case_created',
      caseId,
      { sku: req.sku?.trim() || null, filename: doc.filename }
    );

    return { case_id: caseId };
  }

  createCaseFromFile(
    req: CreateCaseFromFileRequest,
    auth: ApiAuthContext
  ): CreateCaseIngestResponse {
    if (auth.role !== 'analyst' && auth.role !== 'broker') {
      throw new ApiError(403, 'Only an analyst or broker can create a case.');
    }

    const lowerName = req.filename.trim().toLowerCase();
    if (/\.(pdf|png|jpe?g|webp)$/i.test(lowerName)) {
      throw new ApiError(501, DEMO_INGEST_UNSUPPORTED);
    }

    let bytes: Uint8Array;
    try {
      bytes = decodeBase64Bytes(req.content_base64);
    } catch {
      throw new ApiError(400, 'File payload is not valid base64.');
    }

    if (bytes.byteLength === 0) {
      throw new ApiError(400, 'Uploaded file is empty.');
    }
    if (bytes.byteLength > MAX_UPLOAD_BYTES) {
      throw new ApiError(413, 'Uploaded file exceeds the 8 MB limit.');
    }
    if (isNonTextBinaryMagic(bytes)) {
      throw new ApiError(501, DEMO_INGEST_UNSUPPORTED);
    }

    let decodedText: string;
    try {
      decodedText = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
    } catch {
      throw new ApiError(
        415,
        'Unsupported file type. Upload a UTF-8 text file, PDF, PNG, JPEG, or WEBP image.'
      );
    }

    if (!decodedText.trim()) {
      throw new ApiError(422, 'Uploaded text file contains no readable text.');
    }

    const created = this.createCase(
      { text: decodedText, filename: req.filename.trim() || 'uploaded.txt', sku: req.sku },
      auth
    );
    const bundle = this.cases.get(created.case_id);
    if (bundle && bundle.documents[0]) {
      bundle.documents[0].origin = 'uploaded_text';
      bundle.documents[0].media_type = 'text/plain';
      bundle.documents[0].byte_size = bytes.byteLength;
      bundle.documents[0].has_original = false;
    }

    return {
      case_id: created.case_id,
      origin: 'uploaded_text',
      limitations: [],
    };
  }

  createCaseFromUrl(
    _req: CreateCaseFromUrlRequest,
    auth: ApiAuthContext
  ): CreateCaseIngestResponse {
    if (auth.role !== 'analyst' && auth.role !== 'broker') {
      throw new ApiError(403, 'Only an analyst or broker can create a case.');
    }
    throw new ApiError(501, DEMO_INGEST_UNSUPPORTED);
  }

  fetchOriginal(_caseId: string, _docId: string): Blob {
    throw new ApiError(404, 'Original file is not available in demo mode.');
  }

  classifyCase(caseId: string, auth: ApiAuthContext): ClassificationResult {
    const bundle = this.cases.get(caseId);
    if (!bundle) throw new ApiError(404, `Case ${caseId} was not found.`);

    const doc = bundle.documents[0];
    const text = doc?.text ?? '';
    const suspicious = doc ? findSuspiciousSpans(doc.doc_id, text) : [];

    // If the text matches the canonical example fixture (or mentions cotton jersey tee),
    // return the exact fixture decisions with spans mapped onto this document.
    const baseResult = clone(exampleClassification) as ClassificationResult;
    const baseFacts = clone(exampleFacts) as FactSet;
    baseResult.case_id = caseId;
    baseResult.created_at = new Date().toISOString();
    baseFacts.case_id = caseId;
    baseFacts.suspicious_instructions = suspicious;

    const lower = text.toLowerCase();
    const looksMissingFibre = !/(cotton|polyester|nylon|wool|silk|linen|rayon|viscose|%)/i.test(text);
    const looksOutOfScope = /(lithium|battery|electronics|steel pipe|ceramic mug|laptop)/i.test(lower);

    if (looksOutOfScope) {
      baseFacts.facts = {};
      baseFacts.missing = [];
      baseResult.pack_id = null;
      baseResult.hts_code = null;
      baseResult.hts_description = null;
      baseResult.duty = null;
      baseResult.overall_confidence = 0.96;
      baseResult.gate = 'out_of_scope';
      baseResult.gate_reasons = [
        'This product is not clothing (Chapters 61 or 62).',
        'No tariff pack in this system covers this item.',
      ];
      baseResult.decisions = [
        {
          node_id: 'scope',
          answer: 'out_of_scope',
          confidence: 0.96,
          method: 'rule',
          status: 'out_of_scope',
          reasons: ['Product description is outside knitted or woven apparel chapters.'],
          facts_used: [],
          legal_refs: [],
          similar_rulings: [],
          alternatives: {},
        },
      ];
    } else if (looksMissingFibre) {
      // Keep any spans that appear in text; mark fibre_composition missing
      baseFacts.facts = {};
      baseFacts.missing = ['fibre_composition'];
      baseResult.hts_code = null;
      baseResult.hts_description = null;
      baseResult.duty = null;
      baseResult.overall_confidence = 0.0;
      baseResult.gate = 'needs_supplier_info';
      baseResult.missing_facts = ['fibre_composition'];
      baseResult.gate_reasons = [
        'Fibre composition by weight is missing from the supplier document.',
        'Ask the supplier for exact fibre percentages before assigning a tariff code.',
      ];
      baseResult.decisions = [
        baseResult.decisions[0],
        {
          node_id: 'fibre',
          answer: 'UNKNOWN',
          confidence: 0,
          method: 'rule',
          status: 'needs_info',
          reasons: ['No fibre percentages were stated in the supplier document.'],
          facts_used: [],
          legal_refs: baseResult.decisions[3].legal_refs,
          similar_rulings: [],
          alternatives: {},
        },
      ];
    } else if (doc) {
      // Map each fixture fact span onto the submitted document when the quote appears
      const remappedFacts: NonNullable<FactSet['facts']> = {};
      for (const [key, fact] of Object.entries(baseFacts.facts ?? {})) {
        const sources = (fact.sources ?? [])
          .map((span) => {
            const idx = text.toLowerCase().indexOf(span.quote.toLowerCase());
            if (idx >= 0) {
              return {
                doc_id: doc.doc_id,
                start: idx,
                end: idx + span.quote.length,
                quote: text.slice(idx, idx + span.quote.length),
              };
            }
            return null;
          })
          .filter((s): s is NonNullable<typeof s> => s !== null);
        remappedFacts[key] = { ...fact, sources };
      }
      baseFacts.facts = remappedFacts;
      if (suspicious.length > 0) {
        baseResult.gate_reasons = [
          ...baseResult.gate_reasons,
          `Ignored ${suspicious.length} suspicious instruction span(s) in supplier text.`,
        ];
      }
    }

    bundle.facts = baseFacts;
    bundle.result = baseResult;

    this.appendAudit(
      { name: auth.actor, role: auth.role },
      'decision_made',
      caseId,
      {
        hts_code: baseResult.hts_code,
        gate: baseResult.gate,
        suspicious_count: suspicious.length,
      }
    );

    return clone(baseResult);
  }

  getCase(caseId: string): CaseBundle {
    const bundle = this.cases.get(caseId);
    if (!bundle) throw new ApiError(404, `Case ${caseId} was not found.`);
    return clone(bundle);
  }

  listCases(): CaseBundle[] {
    return Array.from(this.cases.values()).map((c) => clone(c));
  }

  overrideFact(
    caseId: string,
    factName: string,
    req: FactOverrideRequest,
    auth: ApiAuthContext
  ): FactSet {
    if (auth.role !== 'analyst' && auth.role !== 'broker') {
      throw new ApiError(403, 'Only an analyst or broker can override a fact.');
    }
    const bundle = this.cases.get(caseId);
    if (!bundle) throw new ApiError(404, `Case ${caseId} was not found.`);

    const existing = bundle.facts.facts?.[factName];
    const nextFacts = { ...(bundle.facts.facts ?? {}) };
    nextFacts[factName] = {
      name: factName,
      value: req.value as NonNullable<FactSet['facts']>[string]['value'],
      unit: existing?.unit ?? null,
      confidence: 1,
      method: 'human',
      sources: [],
      note: req.note,
    };
    bundle.facts = {
      ...bundle.facts,
      facts: nextFacts,
      missing: (bundle.facts.missing ?? []).filter((m) => m !== factName),
    };
    // A corrected fact invalidates every result and draft based on the old facts.
    bundle.result = null;
    bundle.drafts = [];

    this.appendAudit(
      { name: auth.actor, role: auth.role },
      'fact_override',
      caseId,
      { fact_name: factName, note: req.note }
    );

    return clone(bundle.facts);
  }

  approveCase(caseId: string, req: ApproveCaseRequest, auth: ApiAuthContext): RegisterEntry {
    const bundle = this.cases.get(caseId);
    if (auth.role !== 'broker') {
      const detail = 'Only a broker can approve. This attempt was recorded in the audit log.';
      this.appendAudit(
        { name: auth.actor, role: auth.role },
        'action_denied',
        caseId,
        { action: 'register_approve', sku: req.sku, reason: detail }
      );
      throw new ApiError(403, detail);
    }

    if (typeof req.expected_result_created_at !== 'string' || !/T.*(?:Z|[+-]\d{2}:\d{2})$/.test(req.expected_result_created_at) || !Number.isFinite(Date.parse(req.expected_result_created_at))) {
      throw new ApiError(422, 'The visible classification timestamp is required.');
    }
    if (!bundle) throw new ApiError(404, 'Case not found.');
    if (!bundle.result || bundle.result.gate !== 'ready_for_approval' || !bundle.result.hts_code) {
      throw new ApiError(409, 'A current ready classification is required. Refresh the case and classify again.');
    }
    if (bundle.result.created_at !== req.expected_result_created_at) {
      throw new ApiError(409, 'Classification changed. Refresh the case and review the new result before approving.');
    }
    if (bundle.sku != null && bundle.sku !== req.sku) {
      throw new ApiError(409, 'SKU does not match this case. Refresh the case and use its assigned SKU.');
    }
    const sku = req.sku;
    if (typeof sku !== 'string' || !sku.trim()) throw new ApiError(422, 'A SKU code is required before approving.');

    const history = this.register.get(sku) ?? [];
    const prevActive = history.find((e) => e.status === 'active');
    if (prevActive) {
      prevActive.status = 'superseded';
    }

    const nextVersion = history.length > 0 ? Math.max(...history.map((e) => e.version)) + 1 : 1;
    const entry: RegisterEntry = {
      sku,
      version: nextVersion,
      hts_code: bundle.result.hts_code,
      case_id: caseId,
      tariff_edition: bundle.result.tariff_edition,
      approved_by: { name: auth.actor, role: 'broker' },
      approved_at: new Date().toISOString(),
      supersedes_version: prevActive ? prevActive.version : null,
      status: 'active',
      note: req.note?.trim() || null,
    };

    history.push(entry);
    this.register.set(sku, history);
    bundle.sku = sku;

    this.appendAudit(
      { name: auth.actor, role: 'broker' },
      'register_approve',
      caseId,
      { sku, version: nextVersion, hts_code: entry.hts_code, note: entry.note }
    );

    return clone(entry);
  }

  createDraft(
    caseId: string,
    kind: 'supplier_email' | 'ruling_request',
    auth: ApiAuthContext
  ): Draft {
    const bundle = this.cases.get(caseId);
    if (!bundle) throw new ApiError(404, `Case ${caseId} was not found.`);

    if (kind === 'ruling_request' && auth.role !== 'broker') {
      const detail = 'Only a broker can draft a CBP ruling request. This attempt was recorded in the audit log.';
      this.appendAudit(
        { name: auth.actor, role: auth.role },
        'action_denied',
        caseId,
        { action: 'draft_ruling_request', reason: detail }
      );
      throw new ApiError(403, detail);
    }

    const skuLabel = bundle.sku ?? bundle.case_id;
    const htsLabel = bundle.result?.hts_code ?? 'Pending classification';
    const missingList = bundle.facts.missing ?? [];

    const draft: Draft =
      kind === 'supplier_email'
        ? {
            draft_id: `draft_${this.draftCounter++}`,
            kind: 'supplier_email',
            case_id: caseId,
            to: 'supplier-docs@example.com',
            subject: `Product specification clarification needed — ${skuLabel}`,
            body: [
              'Hello,',
              '',
              `We are preparing the US customs tariff classification for ${skuLabel}.`,
              missingList.length > 0
                ? `Please provide written confirmation for these missing facts: ${missingList.join(', ')}.`
                : 'Please confirm the exact fibre percentages by weight and construction details shown on the garment label.',
              '',
              'Best regards,',
              `${auth.actor}`,
            ].join('\n'),
            created_by: { name: auth.actor, role: auth.role },
            created_at: new Date().toISOString(),
            sent: false,
          }
        : {
            draft_id: `draft_${this.draftCounter++}`,
            kind: 'ruling_request',
            case_id: caseId,
            to: 'CBP eRulings Portal (erulings.cbp.gov)',
            subject: `Binding Ruling Request — ${skuLabel} (proposed ${htsLabel})`,
            body: [
              'To: U.S. Customs and Border Protection, National Commodity Specialist Division',
              '',
              `Re: Request for Binding Tariff Classification Ruling for ${skuLabel}`,
              `Proposed HTSUS Classification: ${htsLabel}`,
              `Tariff Edition Referenced: ${bundle.result?.tariff_edition ?? 'HTSUS 2026'}`,
              '',
              'Product Description (from supplier specification):',
              bundle.documents[0]?.text ?? '(No document attached)',
              '',
              'Submitted for broker review prior to manual filing on erulings.cbp.gov.',
            ].join('\n'),
            created_by: { name: auth.actor, role: auth.role },
            created_at: new Date().toISOString(),
            sent: false,
          };

    bundle.drafts.unshift(draft);
    this.appendAudit(
      { name: auth.actor, role: auth.role },
      kind === 'supplier_email' ? 'draft_supplier_email' : 'draft_ruling_request',
      caseId,
      { draft_id: draft.draft_id, sent: false }
    );

    return clone(draft);
  }

  getRegister(): RegisterEntry[] {
    const active: RegisterEntry[] = [];
    for (const versions of this.register.values()) {
      const current = [...versions].reverse().find((v) => v.status === 'active') ?? versions[versions.length - 1];
      if (current) active.push(clone(current));
    }
    return active.sort((a, b) => a.sku.localeCompare(b.sku));
  }

  getRegisterHistory(sku: string): RegisterEntry[] {
    const versions = this.register.get(sku);
    if (!versions) return [];
    return clone(versions).sort((a, b) => b.version - a.version);
  }

  revertRegister(sku: string, req: RevertRegisterRequest, auth: ApiAuthContext): RegisterEntry {
    if (auth.role !== 'broker') {
      const detail = 'Only a broker can revert a register entry. This attempt was recorded in the audit log.';
      this.appendAudit(
        { name: auth.actor, role: auth.role },
        'action_denied',
        null,
        { action: 'register_revert', sku, to_version: req.to_version, reason: detail }
      );
      throw new ApiError(403, detail);
    }

    const note = req.note.trim();
    if (!note) throw new ApiError(400, 'A reason note is required when reverting a tariff code.');

    const versions = this.register.get(sku);
    if (!versions || versions.length === 0) {
      throw new ApiError(404, `SKU ${sku} was not found in the register.`);
    }

    const target = versions.find((v) => v.version === req.to_version);
    if (!target) {
      throw new ApiError(404, `Version ${req.to_version} was not found for SKU ${sku}.`);
    }

    const currentActive = versions.find((v) => v.status === 'active');
    if (currentActive) {
      currentActive.status = 'reverted';
    }

    const nextVersion = Math.max(...versions.map((v) => v.version)) + 1;
    const restored: RegisterEntry = {
      sku,
      version: nextVersion,
      hts_code: target.hts_code,
      case_id: target.case_id,
      tariff_edition: target.tariff_edition,
      approved_by: { name: auth.actor, role: 'broker' },
      approved_at: new Date().toISOString(),
      supersedes_version: currentActive ? currentActive.version : null,
      status: 'active',
      note: `Reverted to version ${target.version}: ${note}`,
    };

    versions.push(restored);
    this.appendAudit(
      { name: auth.actor, role: 'broker' },
      'register_revert',
      restored.case_id,
      { sku, from_version: currentActive?.version ?? null, to_version: target.version, new_version: nextVersion, note }
    );

    return clone(restored);
  }

  getAudit(caseId?: string): AuditEvent[] {
    const filtered = caseId ? this.audit.filter((e) => e.case_id === caseId) : this.audit;
    return clone(filtered).sort((a, b) => b.seq - a.seq);
  }

  verifyAudit(): AuditVerifyResponse {
    for (let i = 0; i < this.audit.length; i += 1) {
      const ev = this.audit[i];
      const expectedPrev = i === 0 ? '0'.repeat(64) : this.audit[i - 1].hash;
      if (ev.prev_hash !== expectedPrev) {
        return { ok: false, first_bad_seq: ev.seq };
      }
      const { hash, ...rest } = ev;
      if (computeEventHash(rest) !== hash) {
        return { ok: false, first_bad_seq: ev.seq };
      }
    }
    return { ok: true, first_bad_seq: null };
  }

  getEvalLatest(): EvalReport[] {
    // Honest demo mode: never fabricate live evaluation metrics when backend/eval is not connected.
    return [];
  }
}

export const mockStore = new MockTariffTrailStore();
