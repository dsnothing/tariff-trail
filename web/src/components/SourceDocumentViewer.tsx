import { useEffect, useMemo, useRef, useState } from 'react';
import { ApiError } from '../types/api';
import type { FactSet, SourceDocument, SourceSpan } from '../types/generated';
import type { TextSegment as DocSegment } from '../types/generated/SourceDocument';

interface SourceDocumentViewerProps {
  documents: SourceDocument[];
  facts: FactSet;
  activeFactNames: string[];
  onSelectFact: (factName: string | null) => void;
  onFetchOriginal?: (docId: string) => Promise<Blob>;
}

interface HighlightRun {
  text: string;
  start: number;
  end: number;
  factNames: string[];
  suspicious: boolean;
}

interface ResolvedSegment {
  start: number;
  end: number;
  kind: DocSegment['kind'];
  page?: number | null;
}

function buildHighlightRuns(
  docText: string,
  docId: string,
  facts: FactSet,
  suspiciousSpans: SourceSpan[],
  rangeStart: number,
  rangeEnd: number
): HighlightRun[] {
  const safeStart = Math.max(0, Math.min(docText.length, rangeStart));
  const safeEnd = Math.max(safeStart, Math.min(docText.length, rangeEnd));
  if (safeEnd <= safeStart) return [];

  const boundaries = new Set<number>([safeStart, safeEnd]);
  const factRanges: { factName: string; start: number; end: number }[] = [];

  for (const [factName, fact] of Object.entries(facts.facts ?? {})) {
    for (const span of fact.sources ?? []) {
      if (span.doc_id !== docId) continue;
      const start = Math.max(safeStart, Math.min(safeEnd, span.start));
      const end = Math.max(start, Math.min(safeEnd, span.end));
      if (end > start) {
        boundaries.add(start);
        boundaries.add(end);
        factRanges.push({ factName, start, end });
      }
    }
  }

  const suspRanges: { start: number; end: number }[] = [];
  for (const span of suspiciousSpans) {
    if (span.doc_id !== docId) continue;
    const start = Math.max(safeStart, Math.min(safeEnd, span.start));
    const end = Math.max(start, Math.min(safeEnd, span.end));
    if (end > start) {
      boundaries.add(start);
      boundaries.add(end);
      suspRanges.push({ start, end });
    }
  }

  const sorted = Array.from(boundaries).sort((a, b) => a - b);
  const runs: HighlightRun[] = [];

  for (let i = 0; i < sorted.length - 1; i += 1) {
    const start = sorted[i];
    const end = sorted[i + 1];
    if (end <= start) continue;

    const matchingFacts = factRanges
      .filter((r) => r.start <= start && r.end >= end)
      .map((r) => r.factName);
    const uniqueFacts = Array.from(new Set(matchingFacts));
    const suspicious = suspRanges.some((r) => r.start <= start && r.end >= end);

    runs.push({
      text: docText.slice(start, end),
      start,
      end,
      factNames: uniqueFacts,
      suspicious,
    });
  }

  return runs;
}

function resolveDocumentSegments(doc: SourceDocument): ResolvedSegment[] {
  const len = doc.text.length;
  if (len === 0) return [];
  const raw = doc.segments ?? [];
  if (raw.length === 0) {
    return [{ start: 0, end: len, kind: 'text' }];
  }

  const ordered = [...raw]
    .map((seg) => ({
      start: Math.max(0, Math.min(len, seg.start)),
      end: Math.max(0, Math.min(len, seg.end)),
      kind: seg.kind,
      page: seg.page,
    }))
    .filter((seg) => seg.end > seg.start)
    .sort((a, b) => a.start - b.start);

  if (ordered.length === 0) {
    return [{ start: 0, end: len, kind: 'text' }];
  }

  const resolved: ResolvedSegment[] = [];
  let cursor = 0;
  for (const seg of ordered) {
    if (seg.start > cursor) {
      resolved.push({ start: cursor, end: seg.start, kind: 'text' });
    }
    const clampedStart = Math.max(cursor, seg.start);
    if (seg.end > clampedStart) {
      resolved.push({
        start: clampedStart,
        end: seg.end,
        kind: seg.kind,
        page: seg.page,
      });
      cursor = seg.end;
    }
  }
  if (cursor < len) {
    resolved.push({ start: cursor, end: len, kind: 'text' });
  }
  return resolved;
}

function hostFromUrl(rawUrl?: string | null): string | null {
  if (!rawUrl) return null;
  try {
    return new URL(rawUrl).host || null;
  } catch {
    return null;
  }
}

function formatOriginLabel(doc: SourceDocument): string {
  const origin = doc.origin ?? 'pasted_text';
  if (origin === 'pasted_text') return 'Pasted text';
  if (origin === 'uploaded_text') return 'Uploaded text file';
  if (origin === 'url_page') {
    const host = hostFromUrl(doc.source_url ?? doc.requested_url);
    return host ? `Web page from ${host}` : 'Web page';
  }
  if (origin === 'pdf') {
    if (typeof doc.page_count === 'number' && doc.page_count > 0) {
      return `PDF with ${doc.page_count} ${doc.page_count === 1 ? 'page' : 'pages'}`;
    }
    return 'PDF document';
  }
  if (origin === 'image_observation') {
    const model = doc.derivation?.model?.trim();
    return model
      ? `Product photo — described by ${model}`
      : 'Product photo';
  }
  return 'Pasted text';
}

function segmentBadgeFor(seg: ResolvedSegment): { label: string; tone: string; testId: string } | null {
  if (seg.kind === 'ocr') {
    return {
      label: seg.page != null ? `Experimental OCR, page ${seg.page}` : 'Experimental OCR',
      tone: 'warn',
      testId: 'segment-badge-ocr',
    };
  }
  if (seg.kind === 'observation') {
    return {
      label: 'Model observation — not a supplier statement',
      tone: 'warn',
      testId: 'segment-badge-observation',
    };
  }
  if (seg.kind === 'visible_text') {
    return {
      label: 'Text visible in photo',
      tone: 'info',
      testId: 'segment-badge-visible-text',
    };
  }
  if (seg.kind === 'limitation') {
    return {
      label: seg.page != null ? `Limitation, page ${seg.page}` : 'Limitation',
      tone: 'neutral',
      testId: 'segment-badge-limitation',
    };
  }
  if (seg.kind === 'text' && seg.page != null) {
    return {
      label: `Page ${seg.page}`,
      tone: 'neutral',
      testId: 'segment-page-marker',
    };
  }
  return null;
}

interface OriginalState {
  loading: boolean;
  error: string | null;
  imageUrl: string | null;
  downloadNote: string | null;
}

export function SourceDocumentViewer({
  documents,
  facts,
  activeFactNames,
  onSelectFact,
  onFetchOriginal,
}: SourceDocumentViewerProps) {
  const activeSet = useMemo(() => new Set(activeFactNames), [activeFactNames]);
  const suspiciousSpans = facts.suspicious_instructions ?? [];
  const [originalByDoc, setOriginalByDoc] = useState<Record<string, OriginalState>>({});
  const objectUrlsRef = useRef<string[]>([]);

  useEffect(() => {
    const urls = objectUrlsRef.current;
    return () => {
      for (const url of urls) {
        URL.revokeObjectURL(url);
      }
      urls.length = 0;
    };
  }, []);

  async function handleViewOriginal(doc: SourceDocument) {
    if (!onFetchOriginal) return;
    const existing = originalByDoc[doc.doc_id];
    if (existing?.imageUrl) {
      URL.revokeObjectURL(existing.imageUrl);
      setOriginalByDoc((prev) => ({
        ...prev,
        [doc.doc_id]: { loading: false, error: null, imageUrl: null, downloadNote: null },
      }));
      return;
    }

    setOriginalByDoc((prev) => ({
      ...prev,
      [doc.doc_id]: { loading: true, error: null, imageUrl: null, downloadNote: null },
    }));

    try {
      const blob = await onFetchOriginal(doc.doc_id);
      const url = URL.createObjectURL(blob);
      objectUrlsRef.current.push(url);
      const isImage =
        blob.type.startsWith('image/') ||
        Boolean(doc.media_type?.startsWith('image/')) ||
        doc.kind === 'photo' ||
        doc.origin === 'image_observation';

      if (isImage) {
        setOriginalByDoc((prev) => ({
          ...prev,
          [doc.doc_id]: { loading: false, error: null, imageUrl: url, downloadNote: null },
        }));
      } else {
        const link = document.createElement('a');
        link.href = url;
        link.download = doc.filename || `${doc.doc_id}.pdf`;
        link.rel = 'noopener';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        setOriginalByDoc((prev) => ({
          ...prev,
          [doc.doc_id]: {
            loading: false,
            error: null,
            imageUrl: null,
            downloadNote: `Downloaded ${doc.filename || 'original file'}.`,
          },
        }));
      }
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.detail
          : err instanceof Error
            ? err.message
            : 'Could not load the original file.';
      setOriginalByDoc((prev) => ({
        ...prev,
        [doc.doc_id]: { loading: false, error: message, imageUrl: null, downloadNote: null },
      }));
    }
  }

  if (documents.length === 0) {
    return (
      <div className="alert alert-info">
        No supplier document is attached to this case yet.
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      {documents.map((doc) => {
        const docSegments = resolveDocumentSegments(doc);
        const hasStructuredSegments = (doc.segments?.length ?? 0) > 0;
        const hasOcrSegments = docSegments.some((s) => s.kind === 'ocr');
        const docSuspiciousCount = suspiciousSpans.filter((s) => s.doc_id === doc.doc_id).length;
        const originLabel = formatOriginLabel(doc);
        const limitations = doc.limitations ?? [];
        const originalState = originalByDoc[doc.doc_id];

        return (
          <div key={doc.doc_id} data-testid={`source-doc-${doc.doc_id}`}>
            <div className="doc-meta-bar">
              <div className="doc-meta-left">
                <span className="mono wrap-anywhere" style={{ fontSize: '12.5px', color: 'var(--ink-secondary)' }}>
                  {doc.filename || doc.doc_id}
                </span>
                <span className="badge badge-info" data-testid="doc-origin-label">
                  {originLabel}
                </span>
              </div>
              <div className="doc-meta-right">
                <span className="badge badge-neutral">Untrusted supplier data</span>
                {doc.has_original && onFetchOriginal && (
                  <button
                    type="button"
                    className="btn btn-sm"
                    data-testid="view-original-button"
                    disabled={originalState?.loading}
                    onClick={() => handleViewOriginal(doc)}
                  >
                    {originalState?.loading
                      ? 'Loading…'
                      : originalState?.imageUrl
                        ? 'Hide original'
                        : 'View original'}
                  </button>
                )}
              </div>
            </div>

            {originalState?.error && (
              <div className="alert alert-danger" role="alert" style={{ marginTop: 0, marginBottom: '10px' }}>
                {originalState.error}
              </div>
            )}

            {originalState?.downloadNote && (
              <div className="alert alert-info" style={{ marginTop: 0, marginBottom: '10px' }}>
                {originalState.downloadNote}
              </div>
            )}

            {originalState?.imageUrl && (
              <figure className="original-preview" data-testid="original-image-preview">
                <img
                  src={originalState.imageUrl}
                  alt={`Original uploaded photo: ${doc.filename || doc.doc_id}`}
                />
                <figcaption className="field-hint">
                  Original uploaded image. Verify visual observations directly against this photo.
                </figcaption>
              </figure>
            )}

            {docSuspiciousCount > 0 && (
              <div className="alert alert-danger" style={{ marginTop: 0, marginBottom: '10px' }}>
                <strong>Ignored instruction detected:</strong>{' '}
                {docSuspiciousCount === 1
                  ? '1 passage looked like an instruction to the system and was ignored.'
                  : `${docSuspiciousCount} passages looked like instructions to the system and were ignored.`}
              </div>
            )}

            {hasOcrSegments && (
              <div
                className="alert alert-warn"
                style={{ marginTop: 0, marginBottom: '10px' }}
                data-testid="ocr-experimental-notice"
              >
                <strong>Experimental OCR:</strong> Text from scanned PDF pages is optional and may
                be incomplete or inaccurate. Verify against the original file or paste and edit the
                text in a new case.
              </div>
            )}

            <div className="doc-paper" data-testid="source-document-text">
              {docSegments.map((docSeg, segIdx) => {
                const runs = buildHighlightRuns(
                  doc.text,
                  doc.doc_id,
                  facts,
                  suspiciousSpans,
                  docSeg.start,
                  docSeg.end
                );
                const badge = hasStructuredSegments ? segmentBadgeFor(docSeg) : null;

                const renderedRuns = runs.map((run, runIdx) => {
                  if (run.suspicious) {
                    return (
                      <span key={`${run.start}-${runIdx}`} data-testid="suspicious-span">
                        <span className="span-suspicious">{run.text}</span>
                        <span className="span-suspicious-tag">
                          Ignored: looked like an instruction
                        </span>
                      </span>
                    );
                  }

                  if (run.factNames.length > 0) {
                    const isActive = run.factNames.some((n) => activeSet.has(n));
                    const primaryFact = run.factNames[0];
                    return (
                      <mark
                        key={`${run.start}-${runIdx}`}
                        className={`span-mark ${isActive ? 'span-mark-active' : ''}`}
                        data-fact-names={run.factNames.join(',')}
                        data-active={isActive ? 'true' : 'false'}
                        tabIndex={0}
                        role="button"
                        aria-label={`Source text for ${run.factNames.join(', ')}`}
                        onMouseEnter={() => onSelectFact(primaryFact)}
                        onMouseLeave={() => onSelectFact(null)}
                        onFocus={() => onSelectFact(primaryFact)}
                        onClick={() =>
                          onSelectFact(activeSet.has(primaryFact) ? null : primaryFact)
                        }
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            onSelectFact(activeSet.has(primaryFact) ? null : primaryFact);
                          }
                        }}
                      >
                        {run.text}
                      </mark>
                    );
                  }

                  return <span key={`${run.start}-${runIdx}`}>{run.text}</span>;
                });

                if (!hasStructuredSegments) {
                  return <span key={`seg-${segIdx}`}>{renderedRuns}</span>;
                }

                return (
                  <div
                    key={`seg-${docSeg.start}-${segIdx}`}
                    className={`doc-segment doc-segment-${docSeg.kind}`}
                    data-segment-kind={docSeg.kind}
                    data-segment-page={docSeg.page ?? undefined}
                  >
                    {badge && (
                      <div className="doc-segment-header">
                        <span
                          className={`badge badge-${badge.tone}`}
                          data-testid={badge.testId}
                        >
                          {badge.label}
                        </span>
                      </div>
                    )}
                    <div className="doc-segment-body">{renderedRuns}</div>
                  </div>
                );
              })}
            </div>

            {limitations.length > 0 && (
              <div className="doc-limitations" data-testid="doc-limitations">
                <div className="doc-limitations-title">Document limitations</div>
                <ul className="reasons-list" style={{ marginTop: '4px' }}>
                  {limitations.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
