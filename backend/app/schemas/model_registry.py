import uuid
from datetime import datetime

from pydantic import BaseModel


class ModelRegistryEntry(BaseModel):
    model_id: uuid.UUID
    model_name: str
    model_type: str
    algorithm: str
    version: str
    status: str
    metrics: dict | None
    created_at: datetime
    promoted_at: datetime | None
