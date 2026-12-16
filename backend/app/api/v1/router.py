from fastapi import APIRouter

from app.api.v1 import admin, allocations, auth, claims, health, listings, location, notifications

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(listings.router)
api_router.include_router(allocations.router)
api_router.include_router(claims.router)
api_router.include_router(location.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.router)
