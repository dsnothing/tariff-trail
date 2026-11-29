import { useMemo } from 'react';
import type { FactSet, SourceDocument, SourceSpan } from '../types/generated';

interface SourceDocumentViewerProps {
  documents: SourceDocument[];
  facts: FactSet;
  activeFactNames: string[];
  onSelectFact: (factName: string | null) => void;
}

interface TextSegment {
  text: string;
  start: number;
  end: number;
  factNames: string[];
  suspicious: boolean;
}

function buildSegments(
  docText: string,
  docId: string,
  facts: FactSet,
  suspiciousSpans: SourceSpan[]
): TextSegment[] {
  const len = docText.length;
  if (len === 0) return [];

  const boundaries = new Set<number>([0, len]);
  const factRanges: { factName: string; start: number; end: number }[] = [];

  for (const [factName, fact] of Object.entries(facts.facts ?? {})) {
    for (const span of fact.sources ?? []) {
      if (span.doc_id !== docId) continue;
      const start = Math.max(0, Math.min(len, span.start));
      const end = Math.max(start, Math.min(len, span.end));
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
    const start = Math.max(0, Math.min(len, span.start));
    const end = Math.max(start, Math.min(len, span.end));
    if (end > start) {
      boundaries.add(start);
      boundaries.add(end);
      suspRanges.push({ start, end });
    }
  }

  const sorted = Array.from(boundaries).sort((a, b) => a - b);
  const segments: TextSegment[] = [];

  for (let i = 0; i < sorted.length - 1; i += 1) {
    const start = sorted[i];
    const end = sorted[i + 1];
    if (end <= start) continue;

    const matchingFacts = factRanges
      .filter((r) => r.start <= start && r.end >= end)
      .map((r) => r.factName);
    const uniqueFacts = Array.from(new Set(matchingFacts));
    const suspicious = suspRanges.some((r) => r.start <= start && r.end >= end);

    segments.push({
      text: docText.slice(start, end),
      start,
      end,
      factNames: uniqueFacts,
      suspicious,
    });
  }

  return segments;
}

export function SourceDocumentViewer({
  documents,
  facts,
  activeFactNames,
  onSelectFact,
}: SourceDocumentViewerProps) {
  const activeSet = useMemo(() => new Set(activeFactNames), [activeFactNames]);
  const suspiciousSpans = facts.suspicious_instructions ?? [];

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
        const segments = buildSegments(doc.text, doc.doc_id, facts, suspiciousSpans);
        const docSuspiciousCount = suspiciousSpans.filter((s) => s.doc_id === doc.doc_id).length;

        return (
          <div key={doc.doc_id}>
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                justifyContent: 'space-between',
                gap: '6px',
                marginBottom: '8px',
              }}
            >
              <span className="mono wrap-anywhere" style={{ fontSize: '12.5px', color: 'var(--ink-secondary)' }}>
                {doc.filename || doc.doc_id}
              </span>
              <span className="badge badge-neutral">
                Untrusted supplier data
              </span>
            </div>

            {docSuspiciousCount > 0 && (
              <div className="alert alert-danger" style={{ marginTop: 0, marginBottom: '10px' }}>
                <strong>Ignored instruction detected:</strong>{' '}
                {docSuspiciousCount === 1
                  ? '1 passage looked like an instruction to the system and was ignored.'
                  : `${docSuspiciousCount} passages looked like instructions to the system and were ignored.`}
              </div>
            )}

            <div className="doc-paper" data-testid="source-document-text">
              {segments.map((seg, idx) => {
                if (seg.suspicious) {
                  return (
                    <span key={`${seg.start}-${idx}`} data-testid="suspicious-span">
                      <span className="span-suspicious">{seg.text}</span>
                      <span className="span-suspicious-tag">
                        Ignored: looked like an instruction
                      </span>
                    </span>
                  );
                }

                if (seg.factNames.length > 0) {
                  const isActive = seg.factNames.some((n) => activeSet.has(n));
                  const primaryFact = seg.factNames[0];
                  return (
                    <mark
                      key={`${seg.start}-${idx}`}
                      className={`span-mark ${isActive ? 'span-mark-active' : ''}`}
                      data-fact-names={seg.factNames.join(',')}
                      data-active={isActive ? 'true' : 'false'}
                      tabIndex={0}
                      role="button"
                      aria-label={`Source text for ${seg.factNames.join(', ')}`}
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
                      {seg.text}
                    </mark>
                  );
                }

                return <span key={`${seg.start}-${idx}`}>{seg.text}</span>;
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
