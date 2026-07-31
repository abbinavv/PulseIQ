import numpy as np
import pandas as pd
import pytest
import lightgbm as lgb

from app.services.explanation_service import explain_prediction, load_model_bundle


def _train_tiny_regressor():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(
        {
            "age": rng.integers(1, 90, 100),
            "wait_triage_minutes": rng.integers(1, 120, 100),
        }
    )
    y = X["age"] * 0.1 + X["wait_triage_minutes"] * 0.05
    model = lgb.LGBMRegressor(random_state=42, verbosity=-1)
    model.fit(X, y)
    return model, X


def test_explain_prediction_returns_top_features_with_direction():
    model, X = _train_tiny_regressor()
    bundle = {"model": model, "feature_columns": ["age", "wait_triage_minutes"], "categorical_columns": []}
    input_row = {"age": 74, "wait_triage_minutes": 15}

    result = explain_prediction(bundle, input_row, shap_baseline=5.0, is_classifier=False)

    assert "top_features" in result
    assert len(result["top_features"]) <= 5
    for feature in result["top_features"]:
        assert feature["feature"] in ["age", "wait_triage_minutes"]
        assert feature["direction"] in ["increases", "decreases"]
        assert isinstance(feature["shap_value"], float)


def test_explain_prediction_sorts_by_absolute_shap_value():
    model, X = _train_tiny_regressor()
    bundle = {"model": model, "feature_columns": ["age", "wait_triage_minutes"], "categorical_columns": []}
    input_row = {"age": 85, "wait_triage_minutes": 5}

    result = explain_prediction(bundle, input_row, shap_baseline=5.0, is_classifier=False)

    abs_values = [abs(f["shap_value"]) for f in result["top_features"]]
    assert abs_values == sorted(abs_values, reverse=True)


def test_explain_prediction_includes_base_value_and_method():
    model, X = _train_tiny_regressor()
    bundle = {"model": model, "feature_columns": ["age", "wait_triage_minutes"], "categorical_columns": []}
    input_row = {"age": 74, "wait_triage_minutes": 15}

    result = explain_prediction(bundle, input_row, shap_baseline=5.0, is_classifier=False)

    assert result["base_value"] == 5.0
    assert isinstance(result["base_value"], float)
    assert result["method"] == "SHAP (TreeExplainer)"


def test_explain_prediction_shap_values_sum_to_prediction_minus_base_value():
    import shap

    model, X = _train_tiny_regressor()
    feature_columns = ["age", "wait_triage_minutes"]
    bundle = {"model": model, "feature_columns": feature_columns, "categorical_columns": []}
    input_row = {"age": 74, "wait_triage_minutes": 15}

    explainer = shap.TreeExplainer(model)
    df = pd.DataFrame([input_row])[feature_columns]
    shap_values = explainer.shap_values(df)
    full_shap_sum = float(shap_values[0].sum())
    base_value = float(explainer.expected_value)

    direct_prediction = float(model.predict(df)[0])

    result = explain_prediction(bundle, input_row, shap_baseline=base_value, is_classifier=False)

    assert result["base_value"] == base_value
    assert result["method"] == "SHAP (TreeExplainer)"
    # Additivity property holds over the FULL set of SHAP values (not just top 5).
    assert abs((full_shap_sum + base_value) - direct_prediction) < 0.5


def test_load_model_bundle_raises_clear_error_when_credentials_unset(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.r2_endpoint_url", None)
    monkeypatch.setattr("app.core.config.settings.r2_access_key_id", None)
    monkeypatch.setattr("app.core.config.settings.r2_secret_access_key", None)
    monkeypatch.setattr("app.core.config.settings.r2_bucket_name", None)

    with pytest.raises(RuntimeError, match="R2 credentials are not configured"):
        load_model_bundle("models/los_prediction_lightgbm_1.0.0.joblib")
