/* eslint-disable */
// Auto-generated from contracts/schemas/DecisionNodeSpec.schema.json. Do not edit by hand.

export type NodeId = string;
export type Question = string;
export type Answers = string[];
/**
 * How a fact or decision was produced.
 */
export type Method = 'rule' | 'model' | 'llm' | 'human';
export type WhyThisMethod = string;
export type DependsOnFacts = string[];
export type DependsOnNodes = string[];
export type MinConfidence = number;
export type Source = string;
export type Edition = string;
export type Excerpt = string;
export type Url = string | null;
export type LegalRefs = LegalRef[];

/**
 * Static description of one typed decision in a pack's decision map.
 */
export interface DecisionNodeSpec {
  node_id: NodeId;
  question: Question;
  answers: Answers;
  method: Method;
  why_this_method: WhyThisMethod;
  depends_on_facts?: DependsOnFacts;
  depends_on_nodes?: DependsOnNodes;
  min_confidence: MinConfidence;
  legal_refs?: LegalRefs;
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
