"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { PredictionInput } from "@/lib/predictions-api";

interface PredictionFormProps {
  sourceDatasetOptions?: string[];
  onSubmit: (input: PredictionInput) => Promise<void>;
  isSubmitting: boolean;
}

const SOURCE_DATASET_OPTIONS = ["ed_overcrowding", "triage_systems"];

export function PredictionForm({ sourceDatasetOptions = SOURCE_DATASET_OPTIONS, onSubmit, isSubmitting }: PredictionFormProps) {
  const [age, setAge] = useState("");
  const [gender, setGender] = useState("");
  const [patientType, setPatientType] = useState("");
  const [arrivalMode, setArrivalMode] = useState("");
  const [triageCategory, setTriageCategory] = useState("");
  const [waitTriageMinutes, setWaitTriageMinutes] = useState("");
  const [waitDoctorMinutes, setWaitDoctorMinutes] = useState("");
  const [sourceDataset, setSourceDataset] = useState(sourceDatasetOptions[0]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    await onSubmit({
      age: age ? Number(age) : null,
      gender: gender || null,
      patient_type: patientType || null,
      arrival_mode: arrivalMode || null,
      triage_category: triageCategory || null,
      wait_triage_minutes: waitTriageMinutes ? Number(waitTriageMinutes) : null,
      wait_doctor_minutes: waitDoctorMinutes ? Number(waitDoctorMinutes) : null,
      source_dataset: sourceDataset,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-4 max-w-xl">
      <div className="flex flex-col gap-1">
        <Label htmlFor="age">Age</Label>
        <Input id="age" type="number" value={age} onChange={(e) => setAge(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="gender">Gender</Label>
        <Input id="gender" value={gender} onChange={(e) => setGender(e.target.value)} placeholder="male / female" />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="patient-type">Patient Type</Label>
        <Input id="patient-type" value={patientType} onChange={(e) => setPatientType(e.target.value)} placeholder="pediatric / trauma / ..." />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="arrival-mode">Arrival Mode</Label>
        <Input id="arrival-mode" value={arrivalMode} onChange={(e) => setArrivalMode(e.target.value)} placeholder="ambulance / walk-in / ..." />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="triage-category">Triage Category</Label>
        <Input id="triage-category" value={triageCategory} onChange={(e) => setTriageCategory(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="source-dataset">Source Dataset</Label>
        <select
          id="source-dataset"
          value={sourceDataset}
          onChange={(e) => setSourceDataset(e.target.value)}
          className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
        >
          {sourceDatasetOptions.map((option) => (
            <option key={option} value={option}>{option}</option>
          ))}
        </select>
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="wait-triage">Wait Triage (minutes)</Label>
        <Input id="wait-triage" type="number" value={waitTriageMinutes} onChange={(e) => setWaitTriageMinutes(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="wait-doctor">Wait Doctor (minutes)</Label>
        <Input id="wait-doctor" type="number" value={waitDoctorMinutes} onChange={(e) => setWaitDoctorMinutes(e.target.value)} />
      </div>
      <div className="col-span-2">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Predicting..." : "Predict"}
        </Button>
      </div>
    </form>
  );
}
