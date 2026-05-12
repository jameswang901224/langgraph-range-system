"""FastAPI server for the range construction web interface."""

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.web.api import router as api_router

logging.getLogger("langgraph").setLevel(logging.ERROR)
logging.getLogger("langgraph.pregel").setLevel(logging.ERROR)

HERE = Path(__file__).parent

app = FastAPI(title="网络靶场智能构建系统")

# Mount static files
static_dir = HERE / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Register API routes
app.include_router(api_router)

# Templates
templates = Jinja2Templates(directory=str(HERE / "templates"))


@app.get("/")
async def index(request: Request):
    """Render the main page."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/build/{thread_id}")
async def build_page(thread_id: str, request: Request):
    """Render the build progress/review page."""
    return templates.TemplateResponse(
        "building.html",
        {"request": request, "thread_id": thread_id},
    )
