/* eslint-disable */
// Auto-generated from contracts/schemas/EvalReport.schema.json. Do not edit by hand.

export type RunId = string;
export type CreatedAt = string;
export type TariffEdition = string;
export type System = 'tariff_trail' | 'plain_llm_baseline';
export type PackId = string | null;
export type NCases = number;
export type Accuracy4 = number;
export type Accuracy6 = number;
export type Accuracy10 = number;
export type AbstainRate = number;
export type AccuracyWhenReady = number | null;
export type CalibrationBuckets = {
  [k: string]: number;
}[];
export type Notes = string[];

export interface EvalReport {
  run_id: RunId;
  created_at: CreatedAt;
  tariff_edition: TariffEdition;
  system: System;
  pack_id: PackId;
  n_cases: NCases;
  accuracy_4: Accuracy4;
  accuracy_6: Accuracy6;
  accuracy_10: Accuracy10;
  abstain_rate: AbstainRate;
  accuracy_when_ready: AccuracyWhenReady;
  calibration_buckets?: CalibrationBuckets;
  notes?: Notes;
}
