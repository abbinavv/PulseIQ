import uuid

from app.models.model_registry import ModelRegistry


def test_model_registry_has_expected_columns():
    entry = ModelRegistry(
        model_name="los_prediction_lightgbm",
        model_type="REGRESSION",
        algorithm="LightGBM",
        version="1.0.0",
        status="DEVELOPMENT",
        training_dataset_hash="abc123",
        training_row_count=16000,
        hyperparameters={"num_leaves": 31},
        metrics={"r2": 0.72, "mae": 1.3},
        artifact_path="models/los_prediction_lightgbm_1.0.0.joblib",
        shap_baseline={"expected_value": 5.2},
    )
    assert entry.model_name == "los_prediction_lightgbm"
    assert entry.model_type == "REGRESSION"
    assert entry.status == "DEVELOPMENT"
    assert entry.hyperparameters == {"num_leaves": 31}
    assert entry.metrics == {"r2": 0.72, "mae": 1.3}
    assert entry.promoted_at is None
    assert entry.promoted_by is None


def test_model_registry_accepts_classification_type():
    entry = ModelRegistry(
        model_name="icu_transfer_lightgbm",
        model_type="CLASSIFICATION",
        algorithm="LightGBM",
        version="1.0.0",
        status="PRODUCTION",
        artifact_path="models/icu_transfer_lightgbm_1.0.0.joblib",
        metrics={"auroc": 0.81, "precision": 0.6, "recall": 0.55},
    )
    assert entry.model_type == "CLASSIFICATION"
    assert entry.metrics["auroc"] == 0.81
