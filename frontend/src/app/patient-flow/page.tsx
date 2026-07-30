import { redirect } from "next/navigation";

import { SankeyChart } from "@/components/patient-flow/sankey-chart";
import { BottleneckList } from "@/components/patient-flow/bottleneck-list";
import { CohortFilter } from "@/components/patient-flow/cohort-filter";
import { fetchBottlenecks, fetchSankeyFlow } from "@/lib/analytics-api";

async function getCurrentUser() {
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

export default async function PatientFlowPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const [sankeyData, bottlenecks] = await Promise.all([fetchSankeyFlow(), fetchBottlenecks()]);

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold">Patient Flow Analytics</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Flow tracked as Arrival Mode → Triage Category → Disposition (simplified from the full
        multi-stage pipeline — richer stage data isn&apos;t available in the current data source).
      </p>

      <div className="mt-6">
        <h2 className="mb-2 text-lg font-semibold">Patient Flow</h2>
        {sankeyData && sankeyData.length > 0 ? <SankeyChart data={sankeyData} /> : <p className="text-sm text-muted-foreground">No data available</p>}
      </div>

      <div className="mt-6">
        <h2 className="mb-2 text-lg font-semibold">Bottlenecks by Patient Type</h2>
        <BottleneckList data={bottlenecks ?? []} />
      </div>

      <div className="mt-6">
        <h2 className="mb-2 text-lg font-semibold">Cohort Explorer</h2>
        <CohortFilter />
      </div>
    </div>
  );
}
