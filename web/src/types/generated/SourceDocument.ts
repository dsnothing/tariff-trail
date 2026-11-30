/* eslint-disable */
// Auto-generated from contracts/schemas/SourceDocument.schema.json. Do not edit by hand.

export type DocId = string;
export type DocKind = 'supplier_spec' | 'invoice' | 'photo' | 'email' | 'user_note' | 'ruling';
export type Filename = string | null;
export type Sha256 = string;
export type ReceivedAt = string;
export type Text = string;
export type Trusted = boolean;
/**
 * How SourceDocument.text was obtained. Older stored documents default to PASTED_TEXT.
 */
export type SourceOrigin = 'pasted_text' | 'uploaded_text' | 'url_page' | 'pdf' | 'image_observation';
export type MediaType = string | null;
export type ByteSize = number | null;
export type RequestedUrl = string | null;
export type SourceUrl = string | null;
export type PageCount = number | null;
export type Start = number;
export type End = number;
export type SegmentKind = 'text' | 'ocr' | 'visible_text' | 'observation' | 'limitation';
export type Page = number | null;
export type DerivedBy = ('local_ocr' | 'provider_ocr' | 'provider_vision') | null;
export type Segments = TextSegment[];
export type Method =
  'none' | 'html_to_text' | 'pdf_text_layer' | 'provider_ocr' | 'provider_vision' | 'local_ocr' | 'mixed';
export type Provider = string | null;
export type Model = string | null;
export type At = string | null;
export type Engine = string | null;
export type EngineVersion = string | null;
export type Language = string | null;
export type Local = boolean | null;
export type Limitations = string[];
export type HasOriginal = boolean;

export interface SourceDocument {
  doc_id: DocId;
  kind: DocKind;
  filename?: Filename;
  sha256: Sha256;
  received_at: ReceivedAt;
  text: Text;
  trusted?: Trusted;
  origin?: SourceOrigin;
  media_type?: MediaType;
  byte_size?: ByteSize;
  requested_url?: RequestedUrl;
  source_url?: SourceUrl;
  page_count?: PageCount;
  segments?: Segments;
  derivation?: Derivation | null;
  limitations?: Limitations;
  has_original?: HasOriginal;
}
/**
 * A half-open character range [start, end) of SourceDocument.text.
 */
export interface TextSegment {
  start: Start;
  end: End;
  kind: SegmentKind;
  page?: Page;
  derived_by?: DerivedBy;
}
export interface Derivation {
  method: Method;
  provider?: Provider;
  model?: Model;
  at?: At;
  engine?: Engine;
  engine_version?: EngineVersion;
  language?: Language;
  local?: Local;
}
