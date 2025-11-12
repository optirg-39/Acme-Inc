import os
import json
import redis

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


def _redis_client():
    return redis.Redis.from_url(REDIS_URL, decode_responses=True)


def set_progress(task_id: str, percent: int, status: str, detail: str = None):
    data = {"task_id": task_id, "percent": int(percent), "status": status}
    if detail:
        data["detail"] = detail
    r = _redis_client()
    r.set(f"upload_progress:{task_id}", json.dumps(data))


def get_progress(task_id: str):
    r = _redis_client()
    raw = r.get(f"upload_progress:{task_id}")
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        return None
