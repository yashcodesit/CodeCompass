"""Create the local FastAPI application served by Uvicorn for CodeCompass."""

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from api.routes import router

app = FastAPI(title="CodeCompass")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.include_router(router)
