# Tariff Trail data

The runtime table loader uses only the Python standard library and the locked
`contracts.normalize_hts` helper. Call `data.hts_table.load_table()` from any
working directory. `get()` returns an exact numbered row; `children()` returns
all ten-digit statistical descendants of a code prefix in source order, including
when the six-digit prefix has no explicit row in the export. Unnumbered rows have
an empty `htsno` and a stable `internal_id` based on chapter and export row index.
`lineage()` retains their descriptions; `effective_rate()` walks actual ancestors.
An unknown/malformed code yields `None`, `[]`, or `''` as appropriate.

## Rebuild processed cases

From the repository root using the project's Python environment:

```powershell
python -m data.scripts.parse_rulings
python -m data.scripts.build_eval_cases
python -m pytest tests/test_contracts.py tests/data -q
```

The parser reads only local `data/raw/cross/*.json` files and snapshots their file
names before reading. Invalid JSON is counted and left intact. It writes one
cleaned record per retained ruling, SHA-256 of the original text, and drop counts.
The builder validates each case against `EvalCase`, requires a current ten-digit
code and a single product, removes duplicate inputs across splits, and uses the
2025-01-01 boundary from the brief. The report's five examples are dev inputs only.
Keep test labels out of pack development. Report counts describe a snapshot;
regenerate after an ongoing downloader stops.

## Official legal notes

`data/raw/notes/*.txt` contain the full notes service output (not summaries),
including section subheading notes and chapter Additional U.S. Notes. Source HTML
is retained for audit. GRI text is extracted from the official PDF, retained next
to it. All five files have official source, release and retrieval-date headers.

To refresh notes, install `pypdf` (only needed for this refresh script), then run:

```powershell
python -m pip install pypdf
python -m data.scripts.fetch_notes
```

Do not call the CROSS search API, guess IDs, or run duplicate downloaders.
`fetch_rulings.py` fetches only supplied known IDs, skips existing files, waits
1.5 seconds per request, and stops after five consecutive errors. A downloaded
file's URL field may contain CBP's transient signed document URL; the parser does
not propagate it into processed records. Stable public ruling URLs are
`https://rulings.cbp.gov/ruling/<ruling_no>`.
