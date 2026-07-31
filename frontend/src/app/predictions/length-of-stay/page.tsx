"use client";

import { useState } from "react";

import { PredictionForm } from "@/components/predictions/prediction-form";
import { ShapBreakdownChart } from "@/components/predictions/shap-breakdown-chart";
import { submitLOSPrediction, type LOSPredictionResponse, type PredictionInput } from "@/lib/predictions-api";

export default function LengthOfStayPredictionPage() {
  const [result, setResult] = useState<LOSPredictionResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(input: PredictionInput) {
    setIsSubmitting(true);
    setError(null);
    try {
      const response = await submitLOSPrediction(input);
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
      <h1 className="text-2xl font-bold">Length of Stay Prediction</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Predicts expected length of stay in hours from intake features, using a LightGBM model
        trained on real emergency department encounters.
      </p>

      <div className="mt-6">
        <PredictionForm onSubmit={handleSubmit} isSubmitting={isSubmitting} />
      </div>

      {error && <p className="mt-4 text-sm text-destructive">{error}</p>}

      {result && (
        <div className="mt-6 max-w-xl">
          <div className="rounded-md border p-4">
            <p className="text-lg font-semibold">
              Predicted stay: {result.prediction.value_hours.toFixed(1)} hours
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
