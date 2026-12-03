"""MetaForge application entry point."""

from __future__ import annotations

import asyncio
import contextlib
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import api, exiftool, formats, store
from .config import APP_NAME, APP_VERSION, CORS_ORIGINS

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


async def _cleanup_loop() -> None:
    while True:
        await asyncio.sleep(3600)
        await asyncio.to_thread(store.cleanup_expired)


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI):
    store.cleanup_expired()
    task = asyncio.create_task(_cleanup_loop())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description="Inspect, edit and embed metadata, XMP packets, code and prompts.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if "Content-Security-Policy" not in response.headers:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
            "frame-src 'self' blob:; object-src 'none'; base-uri 'self'"
        )
    return response


@app.exception_handler(store.NotFoundError)
async def _not_found(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(store.TooLargeError)
async def _too_large(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=413)


@app.exception_handler(store.UnsupportedError)
async def _unsupported(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=415)


@app.exception_handler(store.StoreError)
async def _store_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(exiftool.ExifToolError)
async def _exiftool_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(formats.ValidationError)
async def _validation_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.exception_handler(ValueError)
async def _value_error(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


app.include_router(api.router)

if WEB_DIST.exists():
    assets = WEB_DIST / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404)
        candidate = (WEB_DIST / full_path).resolve()
        if candidate.is_file() and candidate.is_relative_to(WEB_DIST):
            return FileResponse(candidate)
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-cache"})

else:

    @app.get("/", include_in_schema=False)
    def missing_frontend() -> HTMLResponse:
        return HTMLResponse(
            "<h1>MetaForge API is running</h1>"
            "<p>The frontend has not been built. Run <code>cd web &amp;&amp; npm install &amp;&amp; npm run build</code>.</p>"
            "<p>API docs: <a href='/docs'>/docs</a></p>"
        )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "12000")),
        reload=False,
    )
