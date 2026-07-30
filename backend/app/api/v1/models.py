import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.db.session import get_db
from app.models.model_registry import ModelRegistry
from app.models.user import User, UserRole
from app.schemas.model_registry import ModelRegistryEntry

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=list[ModelRegistryEntry])
def list_models(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ModelRegistryEntry]:
    entries = db.query(ModelRegistry).order_by(ModelRegistry.created_at.desc()).all()
    return [ModelRegistryEntry.model_validate(entry, from_attributes=True) for entry in entries]


@router.post("/{model_id}/promote", response_model=ModelRegistryEntry)
def promote_model(
    model_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.OPERATIONS_MANAGER, UserRole.SYSTEM_ADMIN)),
) -> ModelRegistryEntry:
    entry = db.query(ModelRegistry).filter(ModelRegistry.model_id == model_id).first()
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")

    if entry.shap_baseline is None or not entry.artifact_path:
        raise HTTPException(
            status_code=422,
            detail="Model is missing required fields (shap_baseline, artifact_path) and cannot be promoted to production.",
        )

    previous_production = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_name == entry.model_name, ModelRegistry.status == "PRODUCTION")
        .first()
    )
    if previous_production is not None:
        previous_production.status = "DEPRECATED"

    entry.status = "PRODUCTION"
    entry.promoted_at = datetime.now(timezone.utc)
    entry.promoted_by = current_user.user_id

    db.commit()
    db.refresh(entry)
    return ModelRegistryEntry.model_validate(entry, from_attributes=True)
