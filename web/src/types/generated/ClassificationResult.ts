/* eslint-disable */
// Auto-generated from contracts/schemas/ClassificationResult.schema.json. Do not edit by hand.

export type ContractVersion = string;
export type CaseId = string;
export type PackId = string | null;
export type HtsCode = string | null;
export type HtsDescription = string | null;
export type TariffEdition = string;
export type NodeId = string;
export type Answer = string;
export type Confidence = number;
/**
 * How a fact or decision was produced.
 */
export type Method = 'rule' | 'model' | 'llm' | 'human';
export type DecisionStatus = 'decided' | 'needs_info' | 'conflict' | 'out_of_scope' | 'skipped';
export type Reasons = string[];
export type FactsUsed = string[];
export type Source = string;
export type Edition = string;
export type Excerpt = string;
export type Url = string | null;
export type LegalRefs = LegalRef[];
export type RulingNo = string;
export type Date = string | null;
export type HtsCodes = string[];
export type Url1 = string;
export type Similarity = number;
export type SimilarRulings = RulingRef[];
export type Decisions = DecisionResult[];
export type HtsCode1 = string;
export type GeneralRateText = string;
export type AdValoremPct = number | null;
export type SpecificRateText = string | null;
export type DeclaredValue = number | null;
export type Currency = 'USD';
export type EstimatedAmount = number | null;
export type Label = string;
export type HtsReference = string | null;
export type RateText = string;
export type Source1 = string;
export type AsOf = string;
export type ExtraDuties = ExtraDuty[];
export type TradeAgreementClaimed = false;
export type Notes = string[];
export type TariffEdition1 = string;
export type OverallConfidence = number;
/**
 * Final routing for a classification. Nothing is ever filed automatically.
 */
export type Gate = 'ready_for_approval' | 'needs_broker_review' | 'needs_supplier_info' | 'out_of_scope';
export type GateReasons = string[];
export type MissingFacts = string[];
export type CreatedAt = string;

export interface ClassificationResult {
  contract_version?: ContractVersion;
  case_id: CaseId;
  pack_id: PackId;
  hts_code: HtsCode;
  hts_description?: HtsDescription;
  tariff_edition: TariffEdition;
  decisions: Decisions;
  duty?: DutyEstimate | null;
  overall_confidence: OverallConfidence;
  gate: Gate;
  gate_reasons: GateReasons;
  missing_facts?: MissingFacts;
  created_at: CreatedAt;
}
export interface DecisionResult {
  node_id: NodeId;
  answer: Answer;
  confidence: Confidence;
  method: Method;
  status: DecisionStatus;
  reasons: Reasons;
  facts_used?: FactsUsed;
  legal_refs?: LegalRefs;
  similar_rulings?: SimilarRulings;
  alternatives?: Alternatives;
}
/**
 * A citation to the legal text a rule relies on.
 */
export interface LegalRef {
  source: Source;
  edition: Edition;
  excerpt: Excerpt;
  url?: Url;
}
/**
 * A similar past CBP ruling shown as supporting evidence.
 */
export interface RulingRef {
  ruling_no: RulingNo;
  date?: Date;
  hts_codes?: HtsCodes;
  url: Url1;
  similarity: Similarity;
}
export interface Alternatives {
  [k: string]: number;
}
export interface DutyEstimate {
  hts_code: HtsCode1;
  general_rate_text: GeneralRateText;
  ad_valorem_pct?: AdValoremPct;
  specific_rate_text?: SpecificRateText;
  declared_value?: DeclaredValue;
  currency?: Currency;
  estimated_amount?: EstimatedAmount;
  extra_duties?: ExtraDuties;
  trade_agreement_claimed?: TradeAgreementClaimed;
  notes?: Notes;
  tariff_edition: TariffEdition1;
}
export interface ExtraDuty {
  label: Label;
  hts_reference?: HtsReference;
  rate_text: RateText;
  source: Source1;
  as_of: AsOf;
}
