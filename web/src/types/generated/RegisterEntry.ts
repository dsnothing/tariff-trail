/* eslint-disable */
// Auto-generated from contracts/schemas/RegisterEntry.schema.json. Do not edit by hand.

export type Sku = string;
export type Version = number;
export type HtsCode = string;
export type CaseId = string;
export type TariffEdition = string;
export type Name = string;
export type Role = 'system' | 'analyst' | 'broker' | 'admin';
export type ApprovedAt = string;
export type SupersedesVersion = number | null;
export type Status = 'active' | 'superseded' | 'reverted';
export type Note = string | null;

export interface RegisterEntry {
  sku: Sku;
  version: Version;
  hts_code: HtsCode;
  case_id: CaseId;
  tariff_edition: TariffEdition;
  approved_by: Actor;
  approved_at: ApprovedAt;
  supersedes_version?: SupersedesVersion;
  status: Status;
  note?: Note;
}
export interface Actor {
  name: Name;
  role: Role;
}
