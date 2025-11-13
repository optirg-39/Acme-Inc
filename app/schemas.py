# from pydantic import BaseModel
# from typing import Optional


# class UploadResponse(BaseModel):
#     task_id: str


# class ProgressResponse(BaseModel):
#     task_id: str
#     percent: int
#     status: str
#     detail: Optional[str] = None


from pydantic import BaseModel, Field
from typing import Optional

# Upload schemas
class UploadResponse(BaseModel):
    task_id: str

class ProgressResponse(BaseModel):
    task_id: str
    percent: int
    status: str
    detail: Optional[str] = None


# Product schemas
class ProductBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Product name")
    sku: str = Field(..., min_length=1, max_length=100, description="Stock Keeping Unit")
    description: Optional[str] = Field(None, max_length=1000, description="Product description")
    active: bool = Field(True, description="Product active status")


class ProductCreate(ProductBase):
    """Schema for creating a new product"""
    pass


class ProductUpdate(BaseModel):
    """Schema for updating a product - all fields optional"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    sku: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=1000)
    active: Optional[bool] = None


class ProductResponse(ProductBase):
    """Schema for product response"""
    id: int
    
    class Config:
        from_attributes = True  # Pydantic v2 (orm_mode in v1)


class ProductListResponse(BaseModel):
    """Schema for paginated product list"""
    total: int
    page: int
    page_size: int
    total_pages: int
    products: list[ProductResponse]