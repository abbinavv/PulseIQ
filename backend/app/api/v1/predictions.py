from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.model_registry import ModelRegistry
from app.models.user import User
from app.schemas.predictions import (
    Explanation,
    ICUTransferPredictionResponse,
    ICUTransferPredictionValue,
    LOSPredictionResponse,
    LOSPredictionValue,
    PredictionInput,
)
from app.services.explanation_service import explain_prediction, load_model_bundle

router = APIRouter(prefix="/predictions", tags=["predictions"])


def _get_production_model(db: Session, model_name: str) -> ModelRegistry:
    entry = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_name == model_name, ModelRegistry.status == "PRODUCTION")
        .first()
    )
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No production model found for '{model_name}'. Train and promote a model first.",
        )
    return entry


@router.post("/los", response_model=LOSPredictionResponse)
def predict_los(
    payload: PredictionInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LOSPredictionResponse:
    entry = _get_production_model(db, "los_prediction_lightgbm")
    try:
        bundle = load_model_bundle(entry.artifact_path)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Model artifact storage unavailable: {exc}",
        ) from exc

    input_row = payload.model_dump()
    df_row = {col: input_row.get(col) for col in bundle["feature_columns"]}
    import pandas as pd

    df = pd.DataFrame([df_row])[bundle["feature_columns"]]
    for col in bundle["categorical_columns"]:
        df[col] = df[col].astype("category")
    numeric_columns = [col for col in bundle["feature_columns"] if col not in bundle["categorical_columns"]]
    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    predicted_value = float(bundle["model"].predict(df)[0])

    explanation_dict = explain_prediction(
        bundle, df_row, entry.shap_baseline["expected_value"], is_classifier=False
    )

    return LOSPredictionResponse(
        prediction=LOSPredictionValue(value_hours=predicted_value, model_version=entry.version),
        explanation=Explanation(**explanation_dict),
    )


@router.post("/icu-transfer", response_model=ICUTransferPredictionResponse)
def predict_icu_transfer(
    payload: PredictionInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ICUTransferPredictionResponse:
    entry = _get_production_model(db, "icu_transfer_lightgbm")
    try:
        bundle = load_model_bundle(entry.artifact_path)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Model artifact storage unavailable: {exc}",
        ) from exc

    input_row = payload.model_dump()
    df_row = {col: input_row.get(col) for col in bundle["feature_columns"]}
    import pandas as pd

    df = pd.DataFrame([df_row])[bundle["feature_columns"]]
    for col in bundle["categorical_columns"]:
        df[col] = df[col].astype("category")
    numeric_columns = [col for col in bundle["feature_columns"] if col not in bundle["categorical_columns"]]
    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    probability = float(bundle["model"].predict_proba(df)[0][1])

    explanation_dict = explain_prediction(
        bundle, df_row, entry.shap_baseline["expected_value"], is_classifier=True
    )

    return ICUTransferPredictionResponse(
        prediction=ICUTransferPredictionValue(
            probability=probability,
            predicted_class=probability >= 0.5,
            model_version=entry.version,
        ),
        explanation=Explanation(**explanation_dict),
    )
