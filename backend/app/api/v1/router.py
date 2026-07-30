from fastapi import APIRouter

from app.api.v1 import auth, dashboard, models, patient_flow, predictions

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(patient_flow.router)
api_router.include_router(predictions.router)
api_router.include_router(models.router)
