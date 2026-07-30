from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.patient_flow import BottleneckRow, CohortResponse, SankeyRow
from app.services.patient_flow_service import get_bottlenecks, get_cohort, get_sankey_flow

router = APIRouter(prefix="/patient-flow", tags=["patient-flow"])


@router.get("/sankey", response_model=list[SankeyRow])
def sankey(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SankeyRow]:
    return [SankeyRow(**row) for row in get_sankey_flow(db)]


@router.get("/bottlenecks", response_model=list[BottleneckRow])
def bottlenecks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[BottleneckRow]:
    return [BottleneckRow(**row) for row in get_bottlenecks(db)]


@router.get("/cohorts", response_model=CohortResponse)
def cohorts(
    patient_type: str | None = Query(default=None),
    triage_category: str | None = Query(default=None),
    arrival_mode: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CohortResponse:
    return CohortResponse(
        **get_cohort(
            db,
            patient_type=patient_type,
            triage_category=triage_category,
            arrival_mode=arrival_mode,
        )
    )
