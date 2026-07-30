import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Encounter(Base):
    __tablename__ = "encounters"
    __table_args__ = (
        CheckConstraint(
            "source_dataset IN ('ed_overcrowding', 'triage_systems')",
            name="chk_source_dataset",
        ),
        Index("ix_encounters_patient_type", "patient_type"),
        Index("ix_encounters_source_dataset", "source_dataset"),
    )

    encounter_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patients.patient_id", ondelete="SET NULL"), nullable=True
    )
    source_dataset: Mapped[str] = mapped_column(String, nullable=False)
    patient_type: Mapped[str | None] = mapped_column(String, nullable=True)
    arrival_mode: Mapped[str | None] = mapped_column(String, nullable=True)
    triage_category: Mapped[str | None] = mapped_column(String, nullable=True)
    wait_triage_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wait_doctor_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    length_of_stay_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    boarding_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    left_without_being_seen: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    doctor_patient_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    nurse_patient_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    satisfaction_rating: Mapped[str | None] = mapped_column(String, nullable=True)
    disposition: Mapped[str | None] = mapped_column(String, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
