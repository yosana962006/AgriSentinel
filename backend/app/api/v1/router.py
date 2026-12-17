"""API v1 router aggregation."""

from fastapi import APIRouter

from backend.app.api.v1 import auth, crop_health, fields, geo, hazards, health, intelligence, sources

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(sources.router)
api_router.include_router(auth.router)
api_router.include_router(fields.router)
api_router.include_router(geo.router)
api_router.include_router(hazards.router)
api_router.include_router(intelligence.router)
api_router.include_router(crop_health.router)
