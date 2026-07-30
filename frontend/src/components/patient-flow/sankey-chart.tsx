"use client";

import ReactECharts from "echarts-for-react";

import type { SankeyRow } from "@/lib/analytics-api";

export function SankeyChart({ data }: { data: SankeyRow[] }) {
  const nodeNames = new Set<string>();
  const links: { source: string; target: string; value: number }[] = [];

  for (const row of data) {
    const arrival = row.arrival_mode ?? "unknown arrival";
    const triage = row.triage_category ?? "unknown triage";
    const disposition = row.disposition ?? "unknown disposition";

    nodeNames.add(arrival);
    nodeNames.add(triage);
    nodeNames.add(disposition);

    links.push({ source: arrival, target: triage, value: row.count });
    links.push({ source: triage, target: disposition, value: row.count });
  }

  const option = {
    series: [
      {
        type: "sankey",
        data: Array.from(nodeNames).map((name) => ({ name })),
        links,
        emphasis: { focus: "adjacency" },
      },
    ],
    tooltip: { trigger: "item" },
  };

  return <ReactECharts option={option} style={{ height: 400 }} />;
}
