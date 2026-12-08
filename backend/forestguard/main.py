from contextlib import asynccontextmanager
from logging import getLogger

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import api, auth
from .config import FRONTEND_ORIGIN
from .db import Base, engine
from .providers import warm_fire_cache
from .schemas import ErrorResponse

logger = getLogger(__name__)


def create_app(initialize=True):
    @asynccontextmanager
    async def lifespan(_app):
        if initialize:
            Base.metadata.create_all(engine)
            warm_fire_cache()
        yield

    app = FastAPI(title="ForestGuard AI API", version="1.0.0", lifespan=lifespan,
                  responses={422: {"model": ErrorResponse}})
    app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN], allow_credentials=False,
                       allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def authenticated_cache(request: Request, call_next):
        response = await call_next(request)
        if "authorization" in request.headers or request.url.path.startswith("/api/auth/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        codes = {401: "unauthorized", 404: "not_found", 409: "conflict", 422: "invalid_request", 503: "provider_unavailable"}
        return JSONResponse(status_code=exc.status_code, headers=exc.headers, content={
            "error": {"code": codes.get(exc.status_code, "http_error"), "message": str(exc.detail), "fields": []}
        })

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, exc: RequestValidationError):
        fields = [{"field": ".".join(map(str, entry["loc"])), "message": entry["msg"].removeprefix("Value error, ")}
                  for entry in exc.errors()]
        return JSONResponse(status_code=422, content={
            "error": {"code": "validation_error", "message": fields[0]["message"], "fields": fields}
        })

    @app.exception_handler(Exception)
    async def unexpected_error(_request: Request, exc: Exception):
        logger.error("ForestGuard request failed", exc_info=exc)
        return JSONResponse(status_code=500, content={
            "error": {"code": "server_error", "message": "An unexpected server error occurred.", "fields": []}
        })

    app.include_router(auth.router, prefix="/api")
    app.include_router(api.router, prefix="/api")
    return app


app = create_app()
