from fastapi import APIRouter

from app.api.v1.endpoints import ai, health

router = APIRouter(prefix="/api/v1")

router.include_router(health.router)
router.include_router(ai.router)
# analyze and web routers are wired in Phase 5 / Phase 6
