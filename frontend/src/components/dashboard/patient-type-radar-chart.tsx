"use client";

import ReactECharts from "echarts-for-react";

import type { PatientTypeRadarRow } from "@/lib/analytics-api";

export function PatientTypeRadarChart({ data }: { data: PatientTypeRadarRow[] }) {
  const maxWait = Math.max(...data.map((d) => d.avg_wait_minutes ?? 0), 1);
  const maxLos = Math.max(...data.map((d) => d.avg_los_hours ?? 0), 1);

  const option = {
    radar: {
      indicator: [
        { name: "Avg Wait (min)", max: maxWait },
        { name: "Avg LOS (hrs)", max: maxLos },
      ],
    },
    series: [
      {
        type: "radar",
        data: data.map((row) => ({
          value: [row.avg_wait_minutes ?? 0, row.avg_los_hours ?? 0],
          name: row.patient_type,
        })),
      },
    ],
    legend: { data: data.map((row) => row.patient_type) },
  };

  return <ReactECharts option={option} style={{ height: 320 }} />;
}
