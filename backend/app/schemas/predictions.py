from pydantic import BaseModel


class PredictionInput(BaseModel):
    age: int | None = None
    gender: str | None = None
    patient_type: str | None = None
    arrival_mode: str | None = None
    triage_category: str | None = None
    wait_triage_minutes: int | None = None
    wait_doctor_minutes: int | None = None
    source_dataset: str


class FeatureContribution(BaseModel):
    feature: str
    value: str | int | float | None
    shap_value: float
    direction: str


class Explanation(BaseModel):
    top_features: list[FeatureContribution]
    base_value: float
    method: str


class LOSPredictionValue(BaseModel):
    value_hours: float
    model_version: str


class LOSPredictionResponse(BaseModel):
    prediction: LOSPredictionValue
    explanation: Explanation


class ICUTransferPredictionValue(BaseModel):
    probability: float
    predicted_class: bool
    model_version: str


class ICUTransferPredictionResponse(BaseModel):
    prediction: ICUTransferPredictionValue
    explanation: Explanation
