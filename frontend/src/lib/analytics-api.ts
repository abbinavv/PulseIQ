import { cookies } from "next/headers";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface DashboardKPIs {
  avg_wait_triage_minutes: number | null;
  avg_wait_doctor_minutes: number | null;
  avg_length_of_stay_hours: number | null;
  avg_boarding_hours: number | null;
  lwbs_rate: number | null;
  avg_doctor_patient_ratio: number | null;
  encounters_by_patient_type: Record<string, number>;
}

export interface TimePatternRow {
  triage_category: string | null;
  count: number;
}

export interface PatientTypeRadarRow {
  patient_type: string;
  avg_wait_minutes: number | null;
  avg_los_hours: number | null;
}

export interface WaitTimeDistributionRow {
  triage_category: string | null;
  bucket_min: number;
  bucket_max: number;
  count: number;
}

export interface SankeyRow {
  arrival_mode: string | null;
  triage_category: string | null;
  disposition: string | null;
  count: number;
}

export interface BottleneckRow {
  patient_type: string;
  metric: string;
  cohort_avg: number;
  overall_median: number;
  ratio: number;
}

export interface CohortResponse {
  filtered_count: number;
  avg_wait_minutes: number | null;
  avg_los_hours: number | null;
  avg_satisfaction: string | null;
}

async function authorizedFetch<T>(path: string): Promise<T | null> {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;
  if (!accessToken) return null;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });

  if (!response.ok) return null;
  return response.json();
}

export const fetchDashboardKPIs = () => authorizedFetch<DashboardKPIs>("/api/v1/dashboard/kpis");
export const fetchTimePattern = () => authorizedFetch<TimePatternRow[]>("/api/v1/dashboard/charts/time-pattern");
export const fetchPatientTypeRadar = () => authorizedFetch<PatientTypeRadarRow[]>("/api/v1/dashboard/charts/patient-type-radar");
export const fetchWaitTimeDistribution = () => authorizedFetch<WaitTimeDistributionRow[]>("/api/v1/dashboard/charts/wait-time-distribution");
export const fetchSankeyFlow = () => authorizedFetch<SankeyRow[]>("/api/v1/patient-flow/sankey");
export const fetchBottlenecks = () => authorizedFetch<BottleneckRow[]>("/api/v1/patient-flow/bottlenecks");

export function fetchCohort(filters: {
  patient_type?: string;
  triage_category?: string;
  arrival_mode?: string;
}) {
  const params = new URLSearchParams();
  if (filters.patient_type) params.set("patient_type", filters.patient_type);
  if (filters.triage_category) params.set("triage_category", filters.triage_category);
  if (filters.arrival_mode) params.set("arrival_mode", filters.arrival_mode);
  const query = params.toString();
  return authorizedFetch<CohortResponse>(`/api/v1/patient-flow/cohorts${query ? `?${query}` : ""}`);
}
