/* eslint-disable */
// Auto-generated from contracts/schemas/AuditEvent.schema.json. Do not edit by hand.

export type Seq = number;
export type Ts = string;
export type Name = string;
export type Role = 'system' | 'analyst' | 'broker' | 'admin';
export type EventType = string;
export type CaseId = string | null;
export type PrevHash = string;
export type Hash = string;

/**
 * Append-only log. Each event stores the hash of the previous event so any
 * edit to history is detectable.
 */
export interface AuditEvent {
  seq: Seq;
  ts: Ts;
  actor: Actor;
  event_type: EventType;
  case_id?: CaseId;
  details?: Details;
  prev_hash: PrevHash;
  hash: Hash;
}
export interface Actor {
  name: Name;
  role: Role;
}
export interface Details {
  [k: string]: unknown;
}
