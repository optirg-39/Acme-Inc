import logging
from sqlalchemy import func, delete
from app.celery_worker import celery_app
from app.database import SessionLocal
from app.models import Product
from app.utils.progress_tracker import set_progress

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name='app.tasks.bulk_delete.bulk_delete_products')
def bulk_delete_products(self, batch_size: int = 1000):
    """
    Delete all products in batches with progress tracking.
    
    Args:
        batch_size: Number of products to delete per batch
    """
    task_id = self.request.id
    session = SessionLocal()
    
    try:
        # Get total count
        total_count = session.query(func.count(Product.id)).scalar()
        
        if total_count == 0:
            set_progress(task_id, 100, "Completed", detail="No products to delete", deleted_count=0, total_count=0)
            return {"deleted": 0, "total": 0, "message": "No products to delete"}
        
        logger.info(f"Starting bulk delete of {total_count} products in batches of {batch_size}")
        set_progress(task_id, 0, "Starting", detail="Initializing deletion...", deleted_count=0, total_count=total_count)
        
        deleted_count = 0
        batch_number = 1
        total_batches = (total_count + batch_size - 1) // batch_size
        
        while True:
            # Get IDs of next batch
            product_ids = session.query(Product.id).limit(batch_size).all()
            
            if not product_ids:
                # No more products to delete
                break
            
            # Extract IDs from tuples
            ids_to_delete = [pid[0] for pid in product_ids]
            
            # Delete batch
            stmt = delete(Product).where(Product.id.in_(ids_to_delete))
            result = session.execute(stmt)
            session.commit()
            
            # Update counters
            batch_deleted = result.rowcount
            deleted_count += batch_deleted
            
            # Calculate progress
            percent = min(100, int((deleted_count / total_count) * 100))
            
            # Update progress in Redis
            set_progress(
                task_id,
                percent,
                "Deleting",
                detail=f"Batch {batch_number}/{total_batches}",
                deleted_count=deleted_count,
                total_count=total_count,
                current_batch=batch_number,
                total_batches=total_batches
            )
            
            logger.info(f"Deleted batch {batch_number}/{total_batches}: {batch_deleted} products (Total: {deleted_count}/{total_count})")
            
            batch_number += 1
            
            # Safety check to prevent infinite loop
            if batch_deleted == 0:
                break
        
        # Final progress update
        set_progress(
            task_id,
            100,
            "Completed",
            detail=f"Successfully deleted all products",
            deleted_count=deleted_count,
            total_count=total_count
        )
        
        logger.info(f"Bulk delete completed: {deleted_count} products deleted")
        
        return {
            "deleted": deleted_count,
            "total": total_count,
            "message": f"Successfully deleted {deleted_count} products"
        }
        
    except Exception as exc:
        session.rollback()
        logger.exception(f"Bulk delete failed: {exc}")
        
        # Update progress with error
        set_progress(
            task_id,
            0,
            "Failed",
            detail=str(exc),
            deleted_count=deleted_count if 'deleted_count' in locals() else 0,
            total_count=total_count if 'total_count' in locals() else 0
        )
        
        raise
    
    finally:
        session.close()