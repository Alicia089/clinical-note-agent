from fastapi import FastAPI, HTTPException

from .agent import analyze_note
from .llm import client_from_env
from .phi_logger import PHISafeLogger
from .schemas import ClinicalNote, NoteAnalysis

logger = PHISafeLogger(__name__)
app = FastAPI(title="Clinical Note Agent", version="1.0.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyze", response_model=NoteAnalysis)
def analyze(note: ClinicalNote):
    try:
        client = client_from_env()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    try:
        return analyze_note(note.note_text, client)
    except Exception as e:
        # Log only the error type: exception messages can echo note text (PHI).
        logger.error("analysis_failed", error_type=type(e).__name__)
        raise HTTPException(status_code=500, detail="Analysis failed")
