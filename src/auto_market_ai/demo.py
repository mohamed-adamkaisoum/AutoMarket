from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from auto_market_ai.api.main import app as api
from auto_market_ai.config import PROJECT_ROOT

dist = PROJECT_ROOT / "frontend" / "dist"
app = FastAPI(docs_url=None, redoc_url=None)
app.mount("/api", api)
app.mount("/assets", StaticFiles(directory=dist / "assets"))


@app.get("/")
@app.get("/analyse")
@app.get("/marche")
@app.get("/recherche")
def index():
    return FileResponse(dist / "index.html")
