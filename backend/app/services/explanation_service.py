import os
import tempfile

import joblib
import pandas as pd
import shap

from app.services.model_storage import download_model_artifact


def load_model_bundle(artifact_path: str) -> dict:
    # joblib.load executes arbitrary code for untrusted pickle input. Safe here:
    # artifact_path always points at an object *we* wrote to our own R2 bucket
    # during training (model_training.py), never at user-supplied or third-party
    # data. Do not extend this function to load artifacts from any other source
    # without re-evaluating this trust boundary.
    with tempfile.TemporaryDirectory() as tmp_dir:
        local_path = os.path.join(tmp_dir, "model.joblib")
        download_model_artifact(artifact_path, local_path)
        return joblib.load(local_path)


def explain_prediction(
    model_bundle: dict,
    input_row: dict,
    shap_baseline: float,
    is_classifier: bool = False,
) -> dict:
    model = model_bundle["model"]
    feature_columns = model_bundle["feature_columns"]
    categorical_columns = model_bundle["categorical_columns"]

    df = pd.DataFrame([input_row])[feature_columns]
    for col in categorical_columns:
        df[col] = df[col].astype("category")
    numeric_columns = [col for col in feature_columns if col not in categorical_columns]
    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(df)

    if is_classifier and isinstance(shap_values, list):
        shap_values = shap_values[1]

    row_shap_values = shap_values[0]

    contributions = []
    for i, feature in enumerate(feature_columns):
        value = row_shap_values[i]
        contributions.append(
            {
                "feature": feature,
                "value": input_row.get(feature),
                "shap_value": float(value),
                "direction": "increases" if value > 0 else "decreases",
            }
        )

    contributions.sort(key=lambda c: abs(c["shap_value"]), reverse=True)
    return {
        "top_features": contributions[:5],
        "base_value": shap_baseline,
        "method": "SHAP (TreeExplainer)",
    }
