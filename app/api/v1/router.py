from fastapi import APIRouter

from app.api.v1.endpoints import health

router = APIRouter(prefix="/api/v1")

# Registered now; analyze and web routers are wired in Phase 5 / Phase 6
router.include_router(health.router)
