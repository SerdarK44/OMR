"""
OMR Web Application — FastAPI Backend
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import os

from omr_processor import process_omr

app = FastAPI(
    title="OMR Scanner",
    description="Optik Form Okuyucu — ÖSYM tarzı 40 soru, 5 şık",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Allowed file types
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".pdf"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20MB


@app.post("/api/scan")
async def scan_form(file: UploadFile = File(...)):
    """
    Upload an image or PDF of a filled answer sheet.
    Returns JSON with detected answers.
    """
    # Validate file extension
    _, ext = os.path.splitext(file.filename or "")
    if ext.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Desteklenmeyen dosya formatı: {ext}. Desteklenen formatlar: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    # Read file
    file_bytes = await file.read()

    # Validate file size
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"Dosya boyutu çok büyük. Maksimum: {MAX_FILE_SIZE // (1024*1024)}MB"
        )

    if len(file_bytes) == 0:
        raise HTTPException(
            status_code=400,
            detail="Boş dosya gönderildi."
        )

    # Process OMR
    result = process_omr(file_bytes, file.filename or "image.png")

    if not result.get("success"):
        return JSONResponse(status_code=422, content=result)

    return JSONResponse(content=result)


# Serve static files (frontend)
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def serve_frontend():
    """Serve the frontend HTML page."""
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "OMR Scanner API", "docs": "/docs"}
