from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.dashboard import (
    DashboardKPIs,
    PatientTypeRadarRow,
    TimePatternRow,
    WaitTimeDistributionRow,
)
from app.services.analytics_service import (
    get_dashboard_kpis,
    get_patient_type_radar,
    get_time_pattern_chart,
    get_wait_time_distribution,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/kpis", response_model=DashboardKPIs)
def kpis(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardKPIs:
    return DashboardKPIs(**get_dashboard_kpis(db))


@router.get("/charts/time-pattern", response_model=list[TimePatternRow])
def time_pattern(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TimePatternRow]:
    return [TimePatternRow(**row) for row in get_time_pattern_chart(db)]


@router.get("/charts/patient-type-radar", response_model=list[PatientTypeRadarRow])
def patient_type_radar(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PatientTypeRadarRow]:
    return [PatientTypeRadarRow(**row) for row in get_patient_type_radar(db)]


@router.get("/charts/wait-time-distribution", response_model=list[WaitTimeDistributionRow])
def wait_time_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[WaitTimeDistributionRow]:
    return [WaitTimeDistributionRow(**row) for row in get_wait_time_distribution(db)]
