import redis
import json

redis_client = redis.Redis(host='localhost', port=6379, db=0, decode_responses=True)


def set_progress(
    task_id: str,
    percent: int,
    status: str,
    detail: str = None,
    deleted_count: int = None,
    total_count: int = None,
    current_batch: int = None,
    total_batches: int = None
):
    """
    Store task progress in Redis with extended metadata.
    
    Args:
        task_id: Unique task identifier
        percent: Completion percentage (0-100)
        status: Current status (Starting, Deleting, Completed, Failed)
        detail: Additional detail message
        deleted_count: Number of items deleted so far
        total_count: Total number of items to delete
        current_batch: Current batch number
        total_batches: Total number of batches
    """
    data = {
        "percent": percent,
        "status": status,
        "detail": detail
    }
    
    # Add optional fields if provided
    if deleted_count is not None:
        data["deleted_count"] = deleted_count
    
    if total_count is not None:
        data["total_count"] = total_count
    
    if current_batch is not None:
        data["current_batch"] = current_batch
    
    if total_batches is not None:
        data["total_batches"] = total_batches
    
    # Store in Redis with 1 hour expiration
    redis_client.setex(
        f"task_progress:{task_id}",
        3600,
        json.dumps(data)
    )


def get_progress(task_id: str):
    """
    Retrieve task progress from Redis.
    
    Args:
        task_id: Unique task identifier
        
    Returns:
        dict: Progress data or None if not found
    """
    data = redis_client.get(f"task_progress:{task_id}")
    if data:
        return json.loads(data)
    return None


def delete_progress(task_id: str):
    """
    Delete task progress from Redis.
    
    Args:
        task_id: Unique task identifier
    """
    redis_client.delete(f"task_progress:{task_id}")