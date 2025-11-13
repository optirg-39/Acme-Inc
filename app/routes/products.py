from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from typing import Optional
import logging

from app.database import get_db
from app.models import Product
from app.schemas import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductListResponse
)

router = APIRouter(prefix="/products", tags=["Products"])
logger = logging.getLogger(__name__)


@router.get("", response_model=ProductListResponse)
def list_products(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    sku: Optional[str] = Query(None, description="Filter by SKU (partial match)"),
    name: Optional[str] = Query(None, description="Filter by name (partial match)"),
    active: Optional[bool] = Query(None, description="Filter by active status"),
    search: Optional[str] = Query(None, description="Search in name, SKU, or description"),
    db: Session = Depends(get_db)
):
    """
    List products with filtering and pagination.
    
    **Filters:**
    - `sku`: Partial match (case-insensitive)
    - `name`: Partial match (case-insensitive)
    - `active`: Exact match (true/false)
    - `search`: Search across name, SKU, and description
    
    **Pagination:**
    - `page`: Page number (default: 1)
    - `page_size`: Items per page (default: 20, max: 100)
    """
    try:
        # Base query
        query = db.query(Product)
        
        # Apply filters
        if sku:
            query = query.filter(Product.sku.ilike(f"%{sku}%"))
        
        if name:
            query = query.filter(Product.name.ilike(f"%{name}%"))
        
        if active is not None:
            query = query.filter(Product.active == active)
        
        if search:
            search_filter = or_(
                Product.name.ilike(f"%{search}%"),
                Product.sku.ilike(f"%{search}%"),
                Product.description.ilike(f"%{search}%")
            )
            query = query.filter(search_filter)
        
        # Get total count
        total = query.count()
        
        # Calculate pagination
        total_pages = (total + page_size - 1) // page_size  # Ceiling division
        offset = (page - 1) * page_size
        
        # Apply pagination and get results
        products = query.order_by(Product.id.desc()).offset(offset).limit(page_size).all()
        
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "products": products
        }
    
    except Exception as e:
        logger.exception(f"Error listing products: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    """
    Get a single product by ID.
    """
    product = db.query(Product).filter(Product.id == product_id).first()
    
    if not product:
        raise HTTPException(status_code=404, detail=f"Product with ID {product_id} not found")
    
    return product


@router.post("", response_model=ProductResponse, status_code=201)
def create_product(product: ProductCreate, db: Session = Depends(get_db)):
    """
    Create a new product.
    
    **Note:** SKU must be unique.
    """
    try:
        # Check if SKU already exists
        existing = db.query(Product).filter(Product.sku == product.sku.strip().lower()).first()
        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"Product with SKU '{product.sku}' already exists"
            )
        
        # Create new product
        db_product = Product(
            name=product.name,
            sku=product.sku.strip().lower(),
            description=product.description,
            active=product.active
        )
        
        db.add(db_product)
        db.commit()
        db.refresh(db_product)
        
        logger.info(f"Created product: {db_product.id} - {db_product.sku}")
        
        return db_product
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception(f"Error creating product: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: int,
    product_update: ProductUpdate,
    db: Session = Depends(get_db)
):
    """
    Update an existing product.
    
    **Note:** Only provided fields will be updated.
    """
    try:
        # Get existing product
        db_product = db.query(Product).filter(Product.id == product_id).first()
        
        if not db_product:
            raise HTTPException(status_code=404, detail=f"Product with ID {product_id} not found")
        
        # Update fields
        update_data = product_update.model_dump(exclude_unset=True)
        
        # Check SKU uniqueness if SKU is being updated
        if "sku" in update_data:
            new_sku = update_data["sku"].strip().lower()
            if new_sku != db_product.sku:
                existing = db.query(Product).filter(Product.sku == new_sku).first()
                if existing:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Product with SKU '{new_sku}' already exists"
                    )
                update_data["sku"] = new_sku
        
        # Apply updates
        for field, value in update_data.items():
            setattr(db_product, field, value)
        
        db.commit()
        db.refresh(db_product)
        
        logger.info(f"Updated product: {db_product.id} - {db_product.sku}")
        
        return db_product
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception(f"Error updating product: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/{product_id}", response_model=ProductResponse)
def partial_update_product(
    product_id: int,
    product_update: ProductUpdate,
    db: Session = Depends(get_db)
):
    """
    Partially update a product (same as PUT for this API).
    
    **Note:** Only provided fields will be updated.
    """
    return update_product(product_id, product_update, db)


@router.delete("/{product_id}", status_code=204)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    """
    Delete a product by ID.
    
    **Note:** This permanently deletes the product from the database.
    """
    try:
        db_product = db.query(Product).filter(Product.id == product_id).first()
        
        if not db_product:
            raise HTTPException(status_code=404, detail=f"Product with ID {product_id} not found")
        
        db.delete(db_product)
        db.commit()
        
        logger.info(f"Deleted product: {product_id}")
        
        return None  # 204 No Content
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception(f"Error deleting product: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search/count", response_model=dict)
def count_products(
    sku: Optional[str] = Query(None),
    name: Optional[str] = Query(None),
    active: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    print(sku, name, active, search)
    """
    Get count of products matching filters (useful for analytics).
    """
    try:
        query = db.query(func.count(Product.id))
        
        if sku:
            query = query.filter(Product.sku.ilike(f"%{sku}%"))
        
        if name:
            query = query.filter(Product.name.ilike(f"%{name}%"))
        
        if active is not None:
            query = query.filter(Product.active == active)
        
        if search:
            search_filter = or_(
                Product.name.ilike(f"%{search}%"),
                Product.sku.ilike(f"%{search}%"),
                Product.description.ilike(f"%{search}%")
            )
            query = query.filter(search_filter)
        
        count = query.scalar()
        
        return {"count": count}
    
    except Exception as e:
        logger.exception(f"Error counting products: {e}")
        raise HTTPException(status_code=500, detail=str(e))