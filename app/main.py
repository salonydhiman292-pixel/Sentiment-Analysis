from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.sentiment import analyze_dataframe
from app.report import build_report_pdf
from app.storage import WorkspaceStorage


BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
ARTIFACTS_DIR = BASE_DIR / ".artifacts"

import nltk
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt', quiet=True)
    
try:
    nltk.data.find('tokenizers/punkt_tab')
except LookupError:
    try:
        nltk.download('punkt_tab', quiet=True)
    except Exception:
        pass  # Older NLTK might not have or need punkt_tab


app = FastAPI(title="E-Consultation Sentiment Analysis Dashboard", version="2.0")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

storage = WorkspaceStorage(ARTIFACTS_DIR)


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> Any:
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "app_name": "E-Consultation Sentiment Analysis Dashboard",
            "max_upload_mb": 20,
        },
    )


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)) -> JSONResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")

    try:
        raw = await file.read()
    finally:
        await file.close()

    if len(raw) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {e}") from e

    if "comment" not in df.columns:
        raise HTTPException(status_code=400, detail="CSV must contain a 'comment' column.")

    result = analyze_dataframe(df, source_filename=file.filename)
    run_id = storage.save_run(result)

    return JSONResponse(
        {
            "run_id": run_id,
            "source_filename": file.filename,
            "kpis": result.kpis,
            "distribution": result.distribution,
            "polarity_stats": result.polarity_stats,
            "summary": result.summary,
            "insights": result.insights,
            "table": result.table_preview,
            "artifacts": {
                "wordcloud_url": f"/api/run/{run_id}/wordcloud.png",
                "dist_chart_url": f"/api/run/{run_id}/sentiment_distribution.png",
            },
        }
    )


@app.get("/api/run/{run_id}/wordcloud.png")
def get_wordcloud(run_id: str) -> FileResponse:
    path = storage.get_artifact_path(run_id, "wordcloud.png")
    if not path.exists():
        raise HTTPException(status_code=404, detail="Not found.")
    return FileResponse(str(path), media_type="image/png")


@app.get("/api/run/{run_id}/sentiment_distribution.png")
def get_dist_chart(run_id: str) -> FileResponse:
    path = storage.get_artifact_path(run_id, "sentiment_distribution.png")
    if not path.exists():
        raise HTTPException(status_code=404, detail="Not found.")
    return FileResponse(str(path), media_type="image/png")


@app.get("/api/run/{run_id}/report.pdf")
def get_report(run_id: str) -> Response:
    try:
        data = storage.load_result_json(run_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Not found.") from None

    # Load images from storage
    try:
        wordcloud_path = storage.get_artifact_path(run_id, "wordcloud.png")
        wordcloud_png = wordcloud_path.read_bytes() if wordcloud_path.exists() else None
    except Exception:
        wordcloud_png = None

    try:
        dist_path = storage.get_artifact_path(run_id, "sentiment_distribution.png")
        dist_chart_png = dist_path.read_bytes() if dist_path.exists() else None
    except Exception:
        dist_chart_png = None

    pdf_bytes = build_report_pdf(
        created_at_iso=data.get("created_at_iso", ""),
        source_filename=data.get("source_filename", "uploaded.csv"),
        kpis=data.get("kpis", {}),
        distribution=data.get("distribution", {}),
        polarity_stats=data.get("polarity_stats", {}),
        summary=data.get("summary", ""),
        examples=(data.get("insights") or {}).get("examples", {}),
        top_terms=(data.get("insights") or {}).get("top_terms", []),
        wordcloud_png=wordcloud_png,
        dist_chart_png=dist_chart_png,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline; filename=sentiment_report.pdf"},
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _ensure_dirs() -> None:
    os.makedirs(TEMPLATES_DIR, exist_ok=True)
    os.makedirs(STATIC_DIR, exist_ok=True)
    os.makedirs(ARTIFACTS_DIR, exist_ok=True)


_ensure_dirs()

