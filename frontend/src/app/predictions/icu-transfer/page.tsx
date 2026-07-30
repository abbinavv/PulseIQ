"use client";

import { useState } from "react";

import { PredictionForm } from "@/components/predictions/prediction-form";
import { ShapBreakdownChart } from "@/components/predictions/shap-breakdown-chart";
import { submitICUTransferPrediction, type ICUTransferPredictionResponse, type PredictionInput } from "@/lib/predictions-api";

export default function ICUTransferPredictionPage() {
  const [result, setResult] = useState<ICUTransferPredictionResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(input: PredictionInput) {
    setIsSubmitting(true);
    setError(null);
    try {
      const response = await submitICUTransferPrediction(input);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prediction failed");
      setResult(null);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold">ICU Transfer Prediction</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Predicts the probability that a patient&apos;s disposition will be ICU, based on intake
        features. This is a reframing of the original unplanned-transfer design (which would need
        vitals-trajectory data we don&apos;t have) into an intake-time outcome prediction — see the
        Phase 3 design doc for details.
      </p>

      <div className="mt-6">
        <PredictionForm onSubmit={handleSubmit} isSubmitting={isSubmitting} />
      </div>

      {error && <p className="mt-4 text-sm text-destructive">{error}</p>}

      {result && (
        <div className="mt-6 max-w-xl">
          <div className="rounded-md border p-4">
            <p className="text-lg font-semibold">
              ICU probability: {(result.prediction.probability * 100).toFixed(1)}%
            </p>
            <p className="text-sm text-muted-foreground">
              Predicted outcome: {result.prediction.predicted_class ? "ICU" : "Not ICU"}
            </p>
            <p className="text-xs text-muted-foreground">Model version {result.prediction.model_version}</p>
          </div>
          <h2 className="mt-4 mb-2 text-lg font-semibold">Why this prediction?</h2>
          <ShapBreakdownChart data={result.explanation.top_features} />
        </div>
      )}
    </div>
  );
}
