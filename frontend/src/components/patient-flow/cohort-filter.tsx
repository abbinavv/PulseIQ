"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { CohortResponse } from "@/lib/analytics-api";

export function CohortFilter() {
  const [patientType, setPatientType] = useState("");
  const [triageCategory, setTriageCategory] = useState("");
  const [result, setResult] = useState<CohortResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function handleFilter() {
    setIsLoading(true);
    try {
      const params = new URLSearchParams();
      if (patientType) params.set("patient_type", patientType);
      if (triageCategory) params.set("triage_category", triageCategory);

      const response = await fetch(`/api/patient-flow/cohorts?${params.toString()}`);
      if (response.ok) {
        setResult(await response.json());
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3">
        <div className="flex flex-col gap-1">
          <Label htmlFor="patient-type">Patient Type</Label>
          <Input id="patient-type" value={patientType} onChange={(e) => setPatientType(e.target.value)} placeholder="e.g. pediatric" />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="triage-category">Triage Category</Label>
          <Input id="triage-category" value={triageCategory} onChange={(e) => setTriageCategory(e.target.value)} placeholder="e.g. urgent" />
        </div>
        <Button onClick={handleFilter} disabled={isLoading} className="self-end">
          {isLoading ? "Loading..." : "Filter"}
        </Button>
      </div>
      {result && (
        <div className="rounded-md border p-4 text-sm">
          <p>{result.filtered_count} encounters match</p>
          {result.avg_wait_minutes !== null && <p>Avg wait: {result.avg_wait_minutes.toFixed(1)} min</p>}
          {result.avg_los_hours !== null && <p>Avg LOS: {result.avg_los_hours.toFixed(1)} hrs</p>}
          {result.avg_satisfaction && <p>Most common satisfaction: {result.avg_satisfaction}</p>}
        </div>
      )}
    </div>
  );
}
