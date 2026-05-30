from fastapi import APIRouter

from app.api.v1.endpoints import ai, analyze, export, health, learn, learning, transcript

router = APIRouter(prefix="/api/v1")

router.include_router(health.router)
router.include_router(ai.router)
router.include_router(transcript.router)
router.include_router(analyze.router)
router.include_router(learn.router)
router.include_router(learning.router)
router.include_router(export.router)
# web router wired in a future UI phase
