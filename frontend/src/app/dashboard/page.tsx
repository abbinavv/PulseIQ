import { redirect } from "next/navigation";
import Link from "next/link";

import { LogoutButton } from "@/components/logout-button";
import { KPICard } from "@/components/dashboard/kpi-card";
import { PatientTypeRadarChart } from "@/components/dashboard/patient-type-radar-chart";
import { WaitTimeHistogram } from "@/components/dashboard/wait-time-histogram";
import { TriageCategoryChart } from "@/components/dashboard/triage-category-chart";
import {
  fetchDashboardKPIs,
  fetchPatientTypeRadar,
  fetchTimePattern,
  fetchWaitTimeDistribution,
} from "@/lib/analytics-api";

interface CurrentUser {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  department_id: string | null;
}

async function getCurrentUser(): Promise<CurrentUser | null> {
  const { cookies } = await import("next/headers");
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;
  if (!accessToken) return null;

  const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });

  if (!response.ok) return null;
  return response.json();
}

function formatNumber(value: number | null, unit: string): string {
  return value !== null ? `${value.toFixed(1)} ${unit}` : "";
}

export default async function DashboardPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const [kpis, radar, waitDistribution, triagePattern] = await Promise.all([
    fetchDashboardKPIs(),
    fetchPatientTypeRadar(),
    fetchWaitTimeDistribution(),
    fetchTimePattern(),
  ]);

  return (
    <div className="p-8">
      <div className="flex items-start justify-between">
        <h1 className="text-2xl font-bold">Hospital Operations Dashboard</h1>
        <div className="flex items-center gap-4">
          <Link href="/patient-flow" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
            Patient Flow Analytics
          </Link>
          <Link href="/predictions/length-of-stay" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
            LOS Prediction
          </Link>
          <Link href="/predictions/icu-transfer" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
            ICU Transfer Prediction
          </Link>
          <LogoutButton />
        </div>
      </div>
      <p className="mt-2 text-sm text-muted-foreground">
        Signed in as <strong>{user.full_name}</strong> — role: <code>{user.role}</code>
      </p>

      <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        <KPICard label="Avg Triage Wait" value={formatNumber(kpis?.avg_wait_triage_minutes ?? null, "min")} unavailable={!kpis || kpis.avg_wait_triage_minutes === null} />
        <KPICard label="Avg Doctor Wait" value={formatNumber(kpis?.avg_wait_doctor_minutes ?? null, "min")} unavailable={!kpis || kpis.avg_wait_doctor_minutes === null} />
        <KPICard label="Avg Length of Stay" value={formatNumber(kpis?.avg_length_of_stay_hours ?? null, "hrs")} unavailable={!kpis || kpis.avg_length_of_stay_hours === null} />
        <KPICard label="Avg Boarding Time" value={formatNumber(kpis?.avg_boarding_hours ?? null, "hrs")} unavailable={!kpis || kpis.avg_boarding_hours === null} />
        <KPICard label="Left Without Being Seen" value={kpis?.lwbs_rate !== null && kpis?.lwbs_rate !== undefined ? `${(kpis.lwbs_rate * 100).toFixed(1)}%` : ""} unavailable={!kpis || kpis.lwbs_rate === null} />
        <KPICard label="Avg Patients per Doctor" value={formatNumber(kpis?.avg_doctor_patient_ratio ?? null, "patients")} unavailable={!kpis || kpis.avg_doctor_patient_ratio === null} />
        <KPICard label="Bed Occupancy" value="" unavailable />
        <KPICard label="30-Day Readmission" value="" unavailable />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div>
          <h2 className="mb-2 text-lg font-semibold">Encounters by Patient Type</h2>
          {radar && radar.length > 0 ? <PatientTypeRadarChart data={radar} /> : <p className="text-sm text-muted-foreground">No data available</p>}
        </div>
        <div>
          <h2 className="mb-2 text-lg font-semibold">Wait Time Distribution</h2>
          {waitDistribution && waitDistribution.length > 0 ? <WaitTimeHistogram data={waitDistribution} /> : <p className="text-sm text-muted-foreground">No data available</p>}
        </div>
        <div className="lg:col-span-2">
          <h2 className="mb-2 text-lg font-semibold">Encounters by Triage Category</h2>
          {triagePattern && triagePattern.length > 0 ? <TriageCategoryChart data={triagePattern} /> : <p className="text-sm text-muted-foreground">No data available</p>}
        </div>
      </div>
    </div>
  );
}
