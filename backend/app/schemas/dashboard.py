from pydantic import BaseModel


class DashboardKPIs(BaseModel):
    avg_wait_triage_minutes: float | None
    avg_wait_doctor_minutes: float | None
    avg_length_of_stay_hours: float | None
    avg_boarding_hours: float | None
    lwbs_rate: float | None
    avg_doctor_patient_ratio: float | None
    encounters_by_patient_type: dict[str, int]


class TimePatternRow(BaseModel):
    triage_category: str | None
    count: int


class PatientTypeRadarRow(BaseModel):
    patient_type: str
    avg_wait_minutes: float | None
    avg_los_hours: float | None


class WaitTimeDistributionRow(BaseModel):
    triage_category: str | None
    bucket_min: int
    bucket_max: int
    count: int
