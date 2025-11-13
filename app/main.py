from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.routes import upload, products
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
app.include_router(products.router)


# Serve the upload page at /get/upload
@app.get("/upload")
async def get_upload_page():
    return FileResponse("static/index.html")


@app.on_event("startup")
async def on_startup():
    # Just log, don't create tables
    logger.info("Application started")

# @app.get("/")
# async def root():
#     return {"message": "Welcome to Fulfil CSV Import API. Visit /upload to upload files."}


@app.get("/")
async def root():
    return {
        "message": "Welcome to Fulfil CSV Import API",
        "endpoints": {
            "upload_page": "/upload",
            "products_list": "/products",
            "product_detail": "/products/{id}",
            "api_docs": "/docs"
        }
    }

# Serve the products management page
@app.get("/products-page")
async def get_products_page():
    return FileResponse("static/products.html")