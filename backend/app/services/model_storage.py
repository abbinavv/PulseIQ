import boto3

from app.core.config import settings


def _require_r2_credentials() -> None:
    missing = [
        name
        for name, value in [
            ("R2_ENDPOINT_URL", settings.r2_endpoint_url),
            ("R2_ACCESS_KEY_ID", settings.r2_access_key_id),
            ("R2_SECRET_ACCESS_KEY", settings.r2_secret_access_key),
            ("R2_BUCKET_NAME", settings.r2_bucket_name),
        ]
        if not value
    ]
    if missing:
        raise RuntimeError(
            "R2 credentials are not configured. Missing environment variable(s): "
            f"{', '.join(missing)}. Set these in backend/.env before uploading or "
            "downloading model artifacts — see backend/.env.example for the required keys."
        )


def get_r2_client():
    _require_r2_credentials()
    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint_url,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
    )


def upload_model_artifact(local_path: str, object_key: str) -> None:
    client = get_r2_client()
    client.upload_file(local_path, settings.r2_bucket_name, object_key)


def download_model_artifact(object_key: str, local_path: str) -> None:
    client = get_r2_client()
    client.download_file(settings.r2_bucket_name, object_key, local_path)
