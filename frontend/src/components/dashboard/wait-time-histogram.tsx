"use client";

import ReactECharts from "echarts-for-react";

import type { WaitTimeDistributionRow } from "@/lib/analytics-api";

export function WaitTimeHistogram({ data }: { data: WaitTimeDistributionRow[] }) {
  const categories = Array.from(new Set(data.map((d) => `${d.bucket_min}-${d.bucket_max}`)));
  const triageCategories = Array.from(new Set(data.map((d) => d.triage_category ?? "unknown")));

  const series = triageCategories.map((triage) => ({
    name: triage,
    type: "bar",
    stack: "total",
    data: categories.map((bucket) => {
      const [bucketMin] = bucket.split("-").map(Number);
      const match = data.find(
        (d) => d.bucket_min === bucketMin && (d.triage_category ?? "unknown") === triage,
      );
      return match?.count ?? 0;
    }),
  }));

  const option = {
    xAxis: { type: "category", data: categories, name: "Wait time (min)" },
    yAxis: { type: "value", name: "Encounters" },
    series,
    legend: { data: triageCategories },
    tooltip: { trigger: "axis" },
  };

  return <ReactECharts option={option} style={{ height: 320 }} />;
}
