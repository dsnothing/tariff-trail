/* eslint-disable */
// Auto-generated from contracts/schemas/EvalCase.schema.json. Do not edit by hand.

export type CaseId = string;
export type Source = 'cbp_ruling' | 'synthetic' | 'adversarial' | 'pilot';
export type RulingNo = string | null;
export type RulingDate = string | null;
export type Split = 'dev' | 'test';
export type PackId = string;
export type InputText = string;
export type ExpectedHts = string | null;
/**
 * Final routing for a classification. Nothing is ever filed automatically.
 */
export type Gate = 'ready_for_approval' | 'needs_broker_review' | 'needs_supplier_info' | 'out_of_scope';
export type Tags = string[];

export interface EvalCase {
  case_id: CaseId;
  source: Source;
  ruling_no?: RulingNo;
  ruling_date?: RulingDate;
  split: Split;
  pack_id: PackId;
  input_text: InputText;
  expected_hts: ExpectedHts;
  expected_gate?: Gate | null;
  tags?: Tags;
}
