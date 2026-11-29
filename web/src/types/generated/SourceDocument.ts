/* eslint-disable */
// Auto-generated from contracts/schemas/SourceDocument.schema.json. Do not edit by hand.

export type DocId = string;
export type DocKind = 'supplier_spec' | 'invoice' | 'photo' | 'email' | 'user_note' | 'ruling';
export type Filename = string | null;
export type Sha256 = string;
export type ReceivedAt = string;
export type Text = string;
export type Trusted = boolean;

export interface SourceDocument {
  doc_id: DocId;
  kind: DocKind;
  filename?: Filename;
  sha256: Sha256;
  received_at: ReceivedAt;
  text: Text;
  trusted?: Trusted;
}
