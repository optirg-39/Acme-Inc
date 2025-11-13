from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.routes import upload
from app.database import engine
from app.models import Base
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Fulfil CSV Import API")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include routers
app.include_router(upload.router)

# Serve the upload page at /get/upload
@app.get("/upload")
async def get_upload_page():
    return FileResponse("static/index.html")

# Create database tables on startup
# @app.on_event("startup")
# async def on_startup():
#     try:
#         Base.metadata.create_all(bind=engine)
#         logger.info("Database tables created successfully")
#     except Exception as e:
#         logger.error(f"Failed to create tables on startup: {e}")

@app.on_event("startup")
async def on_startup():
    # Just log, don't create tables
    logger.info("Application started")

@app.get("/")
async def root():
    return {"message": "Welcome to Fulfil CSV Import API. Visit /upload to upload files."}