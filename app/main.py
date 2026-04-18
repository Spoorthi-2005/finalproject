from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from pathlib import Path
from .database import Base, engine, run_light_migrations
from .config import settings
from . import models
from .routers import users, transactions, audit, keys, blockchain, ml, otp, notifications, auth as auth_router, dashboards as dashboards_router, scam_detection, parent, analysis, qr

# Create tables and run light migrations
Base.metadata.create_all(bind=engine)
run_light_migrations()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NoCacheMiddleware(BaseHTTPMiddleware):
    """Force browsers to always reload HTML and JS files — prevents stale cache issues."""
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        path = request.url.path
        if path.endswith(".html") or path.endswith(".js") or path == "/":
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

app.add_middleware(NoCacheMiddleware)

# Routers
app.include_router(users.router, prefix=settings.api_prefix)
app.include_router(auth_router.router, prefix=settings.api_prefix)
app.include_router(dashboards_router.router, prefix=settings.api_prefix)
app.include_router(transactions.router, prefix=settings.api_prefix)
app.include_router(audit.router, prefix=settings.api_prefix)
app.include_router(keys.router, prefix=settings.api_prefix)
app.include_router(blockchain.router, prefix=settings.api_prefix)
app.include_router(ml.router, prefix=settings.api_prefix)
app.include_router(otp.router, prefix=settings.api_prefix + "/otp")
app.include_router(notifications.router, prefix=settings.api_prefix)
app.include_router(scam_detection.router, prefix=settings.api_prefix)
app.include_router(parent.router, prefix=settings.api_prefix)
app.include_router(analysis.router, prefix=settings.api_prefix + "/analysis")
app.include_router(qr.router, prefix=settings.api_prefix + "/qr")


@app.get(settings.api_prefix + "/health")
def health():
    return {"status": "ok"}


# Serve static UI AFTER API routes
static_dir = Path(__file__).resolve().parent / "static"
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
