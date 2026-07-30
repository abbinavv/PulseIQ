from pydantic import BaseModel


class SankeyRow(BaseModel):
    arrival_mode: str | None
    triage_category: str | None
    disposition: str | None
    count: int


class BottleneckRow(BaseModel):
    patient_type: str
    metric: str
    cohort_avg: float
    overall_median: float
    ratio: float


class CohortResponse(BaseModel):
    filtered_count: int
    avg_wait_minutes: float | None
    avg_los_hours: float | None
    avg_satisfaction: str | None
