"use client";

import ReactECharts from "echarts-for-react";

import type { TimePatternRow } from "@/lib/analytics-api";

export function TriageCategoryChart({ data }: { data: TimePatternRow[] }) {
  const option = {
    xAxis: { type: "category", data: data.map((d) => d.triage_category ?? "unknown") },
    yAxis: { type: "value", name: "Encounters" },
    series: [{ type: "bar", data: data.map((d) => d.count) }],
    tooltip: { trigger: "axis" },
  };

  return <ReactECharts option={option} style={{ height: 320 }} />;
}
