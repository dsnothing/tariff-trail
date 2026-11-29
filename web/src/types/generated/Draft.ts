/* eslint-disable */
// Auto-generated from contracts/schemas/Draft.schema.json. Do not edit by hand.

export type DraftId = string;
export type Kind = 'supplier_email' | 'ruling_request' | 'entry_line';
export type CaseId = string;
export type To = string | null;
export type Subject = string | null;
export type Body = string;
export type Name = string;
export type Role = 'system' | 'analyst' | 'broker' | 'admin';
export type CreatedAt = string;
export type Sent = false;

/**
 * Text the system wrote for a human to review and send. Never sent automatically.
 */
export interface Draft {
  draft_id: DraftId;
  kind: Kind;
  case_id: CaseId;
  to?: To;
  subject?: Subject;
  body: Body;
  created_by: Actor;
  created_at: CreatedAt;
  sent?: Sent;
}
export interface Actor {
  name: Name;
  role: Role;
}
