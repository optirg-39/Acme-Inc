import logging
from fastapi import FastAPI

from app.routes import upload as upload_router
from app.database import engine
from app.models import Base

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Fulfil - CSV Import Service")

app.include_router(upload_router.router)


@app.on_event("startup")
def on_startup():
    # Ensure DB tables exist for convenience (production may use migrations)
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables ensured on startup")
    except Exception:
        logger.exception("Failed to create tables on startup")
