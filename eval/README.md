# Evaluation harness

From the project root, using the project Python environment:

```sh
python -m pytest tests/test_contracts.py tests/eval -q
python -m eval.run_eval --split dev --system dummy --max-cases 20
```

If the machine's shared pytest temp directory is inaccessible, add
`--basetemp eval/.pytest-tmp` to the pytest command. This confines test temporary
files to the evaluation folder.

The dummy always returns no code, zero confidence, and `needs_supplier_info`.
It never imports the engine or calls an LLM. If the real dev file is absent,
only dummy/dev automatically uses `cases/synthetic_dev.jsonl` (20 explicitly
synthetic harness fixtures). Missing real test data is always an error.
Use `--cases-file eval/cases/synthetic_dev.jsonl` to force the fixture for a
reproducible smoke test even after real data arrives.

```sh
python -m eval.run_eval --split test --system tariff_trail --workers 4
python -m eval.run_eval --split test --system plain_llm_baseline --workers 4
python -m eval.run_eval --split test --system dummy --include-adversarial
```

Live commands require the lead's engine/adapter and an authorized provider
configuration. Do not run them as part of harness verification. Both systems
receive exactly the product text; expected labels, tags, source metadata and
pack hints never go into model prompts. Baseline system text is exactly
`baseline_prompt.md`, stripped of its trailing newline; user text is exactly
`EvalCase.input_text`. Each uncached baseline case makes one adapter call.

`--pack`, `--max-cases`, `--workers`, `--cache-dir` and `--output-dir` restrict
scope or change storage. Case order is retained with concurrent execution.
Exceptions stop the run rather than silently dropping failures or claiming
an incomplete benchmark succeeded. Completed predictions are cached for retry.

Cache keys include requested system, case ID, text SHA-256, harness version,
prompt, provider and model. Cache payloads contain only raw EvalPrediction
values; labels are rescored on every run. **Use a fresh `--cache-dir` after
engine, pack or tariff-table changes.** This manual invalidation is required;
the cache does not discover those dependencies. Latency in a cached result is
the original uncached latency. No API keys are read or stored by the harness.

Each run writes contract-valid predictions and report, a readable summary,
and metadata with dataset hash, source counts and expected-gate check totals.
Adversarial cases are added only to their declared split. Reports never copy
input text or expected tariff labels. Keep cache/report access restricted to
evaluation workers; product packs must not read them.

Code accuracy at 4/6/10 digits uses **all selected cases** as denominator.
Abstentions count as wrong even if a tentative code matches. Cases without a
code label also count as wrong; expected-gate checks are separately reported
in metadata/summary so mixed safety sets cannot inflate classification scores.
Accuracy when ready uses only ready cases and is null when there are none.
Baseline readiness is confidence >=0.85. Calibration bands are left-closed,
right-open, except the last band includes 1; a zero-count bucket is unmeasured.

Locked-contract limitations (no contracts changed):

- Dummy is not an allowed system enum. Its files use `tariff_trail` as the
  contract placeholder, with `dummy-` run IDs, conspicuous notes, summary title
  and metadata identifying **DUMMY HARNESS ONLY, NOT MODEL PERFORMANCE**.
- EvalCase has no declared-value or expected-duty fields. `duty_error_usd`
  can compute an absolute error from explicit reference amounts and value,
  but runner duty errors remain null. Do not infer reference duty from text.
- The report tariff edition remains `unknown`; the locked prediction/cache
  format has no edition field. Do not claim edition-matched live results
  until the lead resolves edition provenance.

These tools verify the harness, not live model quality. No real evaluation
counts or model-performance claims follow from dummy or synthetic runs.
