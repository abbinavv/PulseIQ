"use client";

import ReactECharts from "echarts-for-react";

import type { FeatureContribution } from "@/lib/predictions-api";

export function ShapBreakdownChart({ data }: { data: FeatureContribution[] }) {
  const sorted = [...data].reverse();

  const option = {
    xAxis: { type: "value", name: "SHAP value (impact on prediction)" },
    yAxis: {
      type: "category",
      data: sorted.map((f) => `${f.feature} = ${f.value ?? "unset"}`),
    },
    series: [
      {
        type: "bar",
        data: sorted.map((f) => ({
          value: f.shap_value,
          itemStyle: { color: f.direction === "increases" ? "#d9480f" : "#2f9e44" },
        })),
      },
    ],
    tooltip: { trigger: "axis" },
    grid: { left: 160 },
  };

  return <ReactECharts option={option} style={{ height: 280 }} />;
}
