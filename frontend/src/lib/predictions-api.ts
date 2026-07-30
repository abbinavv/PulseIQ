export interface PredictionInput {
  age: number | null;
  gender: string | null;
  patient_type: string | null;
  arrival_mode: string | null;
  triage_category: string | null;
  wait_triage_minutes: number | null;
  wait_doctor_minutes: number | null;
  source_dataset: string;
}

export interface FeatureContribution {
  feature: string;
  value: string | number | null;
  shap_value: number;
  direction: "increases" | "decreases";
}

export interface Explanation {
  top_features: FeatureContribution[];
  base_value: number;
  method: string;
}

export interface LOSPredictionResponse {
  prediction: { value_hours: number; model_version: string };
  explanation: Explanation;
}

export interface ICUTransferPredictionResponse {
  prediction: { probability: number; predicted_class: boolean; model_version: string };
  explanation: Explanation;
}

async function submitPrediction<T>(path: string, input: PredictionInput): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Prediction failed" }));
    throw new Error(body.detail ?? "Prediction failed");
  }

  return response.json();
}

export const submitLOSPrediction = (input: PredictionInput) =>
  submitPrediction<LOSPredictionResponse>("/api/predictions/los", input);

export const submitICUTransferPrediction = (input: PredictionInput) =>
  submitPrediction<ICUTransferPredictionResponse>("/api/predictions/icu-transfer", input);
