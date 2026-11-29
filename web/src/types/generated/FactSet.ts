/* eslint-disable */
// Auto-generated from contracts/schemas/FactSet.schema.json. Do not edit by hand.

export type CaseId = string;
export type Name = string;
export type Value =
  | string
  | number
  | boolean
  | {
      [k: string]: number;
    }
  | string[]
  | null;
export type Unit = string | null;
export type Confidence = number;
/**
 * How a fact or decision was produced.
 */
export type Method = 'rule' | 'model' | 'llm' | 'human';
export type DocId = string;
export type Start = number;
export type End = number;
export type Quote = string;
export type Sources = SourceSpan[];
export type Note = string | null;
export type Name1 = string;
export type Values = Fact[];
export type Explanation = string;
export type Conflicts = FactConflict[];
export type Missing = string[];
export type SuspiciousInstructions = SourceSpan[];

export interface FactSet {
  case_id: CaseId;
  facts?: Facts;
  conflicts?: Conflicts;
  missing?: Missing;
  suspicious_instructions?: SuspiciousInstructions;
}
export interface Facts {
  [k: string]: Fact;
}
export interface Fact {
  name: Name;
  value: Value;
  unit?: Unit;
  confidence: Confidence;
  method: Method;
  sources?: Sources;
  note?: Note;
}
/**
 * Exact location of the text a fact came from.
 */
export interface SourceSpan {
  doc_id: DocId;
  start: Start;
  end: End;
  quote: Quote;
}
export interface FactConflict {
  name: Name1;
  values: Values;
  explanation: Explanation;
}
