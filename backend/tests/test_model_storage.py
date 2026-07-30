import pytest

from app.services.model_storage import download_model_artifact, upload_model_artifact


def test_upload_raises_clear_error_when_credentials_unset(monkeypatch, tmp_path):
    monkeypatch.setattr("app.core.config.settings.r2_endpoint_url", None)
    monkeypatch.setattr("app.core.config.settings.r2_access_key_id", None)
    monkeypatch.setattr("app.core.config.settings.r2_secret_access_key", None)
    monkeypatch.setattr("app.core.config.settings.r2_bucket_name", None)

    local_file = tmp_path / "model.joblib"
    local_file.write_text("fake model bytes")

    with pytest.raises(RuntimeError, match="R2 credentials are not configured"):
        upload_model_artifact(str(local_file), "models/test_model_1.0.0.joblib")


def test_download_raises_clear_error_when_credentials_unset(monkeypatch, tmp_path):
    monkeypatch.setattr("app.core.config.settings.r2_endpoint_url", None)
    monkeypatch.setattr("app.core.config.settings.r2_access_key_id", None)
    monkeypatch.setattr("app.core.config.settings.r2_secret_access_key", None)
    monkeypatch.setattr("app.core.config.settings.r2_bucket_name", None)

    local_path = tmp_path / "downloaded_model.joblib"

    with pytest.raises(RuntimeError, match="R2 credentials are not configured"):
        download_model_artifact("models/test_model_1.0.0.joblib", str(local_path))
