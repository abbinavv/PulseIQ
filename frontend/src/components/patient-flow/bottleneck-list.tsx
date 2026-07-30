import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

import type { BottleneckRow } from "@/lib/analytics-api";

export function BottleneckList({ data }: { data: BottleneckRow[] }) {
  if (data.length === 0) {
    return <p className="text-sm text-muted-foreground">No bottlenecks detected — all cohorts within 1.5x the overall median.</p>;
  }

  return (
    <div className="flex flex-col gap-3">
      {data.map((row) => (
        <Card key={`${row.patient_type}-${row.metric}`}>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">
              {row.patient_type} — {row.metric.replace(/_/g, " ")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              {row.cohort_avg.toFixed(1)} avg vs. {row.overall_median.toFixed(1)} overall median —{" "}
              <strong>{row.ratio.toFixed(1)}x</strong>
            </p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
