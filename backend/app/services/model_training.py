import uuid
from datetime import datetime, timezone

import lightgbm as lgb
import pandas as pd
from sklearn.metrics import mean_absolute_error, precision_score, r2_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sqlalchemy.orm import Session

from app.models.encounter import Encounter
from app.models.patient import Patient

FEATURE_COLUMNS = [
    "age",
    "gender",
    "patient_type",
    "arrival_mode",
    "triage_category",
    "wait_triage_minutes",
    "wait_doctor_minutes",
    "source_dataset",
]

CATEGORICAL_COLUMNS = ["gender", "patient_type", "arrival_mode", "triage_category", "source_dataset"]


def build_feature_dataframe(db: Session) -> pd.DataFrame:
    rows = (
        db.query(
            Patient.age,
            Patient.gender,
            Encounter.patient_type,
            Encounter.arrival_mode,
            Encounter.triage_category,
            Encounter.wait_triage_minutes,
            Encounter.wait_doctor_minutes,
            Encounter.source_dataset,
            Encounter.length_of_stay_hours,
            Encounter.disposition,
        )
        .outerjoin(Patient, Encounter.patient_id == Patient.patient_id)
        .all()
    )

    df = pd.DataFrame(
        rows,
        columns=[
            "age",
            "gender",
            "patient_type",
            "arrival_mode",
            "triage_category",
            "wait_triage_minutes",
            "wait_doctor_minutes",
            "source_dataset",
            "length_of_stay_hours",
            "disposition",
        ],
    )
    df["is_icu_transfer"] = (df["disposition"] == "icu").astype(int)
    df = df.drop(columns=["disposition"])

    for col in CATEGORICAL_COLUMNS:
        df[col] = df[col].astype("category")

    return df


def _cast_categorical_columns(X: pd.DataFrame) -> pd.DataFrame:
    X = X.copy()
    for col in CATEGORICAL_COLUMNS:
        if col in X.columns and not isinstance(X[col].dtype, pd.CategoricalDtype):
            X[col] = X[col].astype("category")
    return X


class _CategoricalCastingLGBMRegressor(lgb.LGBMRegressor):
    """LGBMRegressor subclass that casts known categorical columns to pandas
    ``category`` dtype before prediction, since LightGBM requires categorical
    dtype (not raw strings) at both fit and predict time, and callers may
    pass either. A real subclass (not a monkeypatched instance) so the
    fitted model remains picklable via joblib."""

    def predict(self, X, *args, **kwargs):
        return super().predict(_cast_categorical_columns(X), *args, **kwargs)


class _CategoricalCastingLGBMClassifier(lgb.LGBMClassifier):
    """Classifier counterpart of _CategoricalCastingLGBMRegressor."""

    def predict(self, X, *args, **kwargs):
        return super().predict(_cast_categorical_columns(X), *args, **kwargs)

    def predict_proba(self, X, *args, **kwargs):
        return super().predict_proba(_cast_categorical_columns(X), *args, **kwargs)


def train_los_model(df: pd.DataFrame) -> tuple[lgb.LGBMRegressor, dict]:
    X = _cast_categorical_columns(df[FEATURE_COLUMNS])
    y = df["length_of_stay_hours"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=df["source_dataset"]
    )

    model = _CategoricalCastingLGBMRegressor(random_state=42, verbosity=-1)
    model.fit(X_train, y_train, categorical_feature=CATEGORICAL_COLUMNS)

    predictions = model.predict(X_test)
    metrics = {
        "r2": float(r2_score(y_test, predictions)),
        "mae": float(mean_absolute_error(y_test, predictions)),
    }
    return model, metrics


def train_icu_transfer_model(df: pd.DataFrame) -> tuple[lgb.LGBMClassifier, dict]:
    X = _cast_categorical_columns(df[FEATURE_COLUMNS])
    y = df["is_icu_transfer"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=df["source_dataset"]
    )

    model = _CategoricalCastingLGBMClassifier(random_state=42, verbosity=-1, class_weight="balanced")
    model.fit(X_train, y_train, categorical_feature=CATEGORICAL_COLUMNS)

    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = model.predict(X_test)
    metrics = {
        "auroc": float(roc_auc_score(y_test, probabilities)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
    }
    return model, metrics


def train_and_register_all_models(db: Session) -> list[uuid.UUID]:
    import hashlib
    import os
    import tempfile

    import joblib
    import shap

    from app.models.model_registry import ModelRegistry
    from app.services.model_storage import upload_model_artifact

    df = build_feature_dataframe(db)
    dataset_hash = hashlib.sha256(pd.util.hash_pandas_object(df, index=True).values.tobytes()).hexdigest()[:16]
    row_count = len(df)

    model_ids: list[uuid.UUID] = []

    los_model, los_metrics = train_los_model(df)
    los_explainer = shap.TreeExplainer(los_model)
    los_expected_value = los_explainer.expected_value
    if isinstance(los_expected_value, (list, tuple)):
        los_expected_value = los_expected_value[0]

    with tempfile.TemporaryDirectory() as tmp_dir:
        local_path = os.path.join(tmp_dir, "los_prediction_lightgbm_1.0.0.joblib")
        joblib.dump({"model": los_model, "feature_columns": FEATURE_COLUMNS, "categorical_columns": CATEGORICAL_COLUMNS}, local_path)
        object_key = "models/los_prediction_lightgbm_1.0.0.joblib"
        upload_model_artifact(local_path, object_key)

    los_entry = ModelRegistry(
        model_name="los_prediction_lightgbm",
        model_type="REGRESSION",
        algorithm="LightGBM",
        version="1.0.0",
        status="DEVELOPMENT",
        training_dataset_hash=dataset_hash,
        training_row_count=row_count,
        hyperparameters=los_model.get_params(),
        metrics=los_metrics,
        artifact_path=object_key,
        shap_baseline={"expected_value": float(los_expected_value)},
    )
    db.add(los_entry)
    db.flush()
    model_ids.append(los_entry.model_id)

    icu_model, icu_metrics = train_icu_transfer_model(df)
    icu_explainer = shap.TreeExplainer(icu_model)
    icu_expected_value = icu_explainer.expected_value
    if isinstance(icu_expected_value, (list, tuple)):
        icu_expected_value = icu_expected_value[1] if len(icu_expected_value) > 1 else icu_expected_value[0]

    with tempfile.TemporaryDirectory() as tmp_dir:
        local_path = os.path.join(tmp_dir, "icu_transfer_lightgbm_1.0.0.joblib")
        joblib.dump({"model": icu_model, "feature_columns": FEATURE_COLUMNS, "categorical_columns": CATEGORICAL_COLUMNS}, local_path)
        object_key = "models/icu_transfer_lightgbm_1.0.0.joblib"
        upload_model_artifact(local_path, object_key)

    icu_entry = ModelRegistry(
        model_name="icu_transfer_lightgbm",
        model_type="CLASSIFICATION",
        algorithm="LightGBM",
        version="1.0.0",
        status="DEVELOPMENT",
        training_dataset_hash=dataset_hash,
        training_row_count=row_count,
        hyperparameters=icu_model.get_params(),
        metrics=icu_metrics,
        artifact_path=object_key,
        shap_baseline={"expected_value": float(icu_expected_value)},
    )
    db.add(icu_entry)
    db.flush()
    model_ids.append(icu_entry.model_id)

    db.commit()
    return model_ids


if __name__ == "__main__":
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        ids = train_and_register_all_models(session)
        print(f"Trained and registered {len(ids)} models: {ids}")
        print("Both models are in DEVELOPMENT status.")
        print("Promote each to production via: POST /api/v1/models/{model_id}/promote")
    finally:
        session.close()
