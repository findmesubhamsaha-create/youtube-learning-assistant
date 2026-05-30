from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness probe")
async def health_check() -> JSONResponse:
    return JSONResponse({"status": "ok"})


@router.get("/ready", summary="Readiness probe")
async def readiness_check() -> JSONResponse:
    # Placeholder: Phase 2 completion will add AI client reachability checks here
    return JSONResponse({"status": "ready"})
