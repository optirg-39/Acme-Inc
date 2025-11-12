import os
import csv
import math
import logging
from typing import List


from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.celery_worker import celery_app
from app.database import SessionLocal, engine
from app.models import Product, Base
from app.utils.progress_tracker import set_progress

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name='app.tasks.import_csv.import_products_from_csv')
def import_products_from_csv(self, file_path: str, chunk_size: int = 10000):
    task_id = self.request.id
    set_progress(task_id, 0, "Parsing CSV")

    # ensure table exists (for first-run convenience)
    Base.metadata.create_all(bind=engine)

    total_rows = 0
    try:
        # First pass to count rows if possible (to provide progress); but counting large file may be heavy.
        # We'll estimate by counting lines quickly.
        with open(file_path, "r", newline="", encoding="utf-8") as f:
            for _ in f:
                total_rows += 1
    except Exception as e:
        logger.exception("Failed to count CSV rows: %s", e)
        # fallback to unknown total
        total_rows = 0

    try:
        with open(file_path, "r", newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            batch: List[dict] = []
            processed = 0
            # If we counted header in total_rows, adjust (if header exists)
            # We'll not rely on total_rows strictly if it's 0.

            set_progress(task_id, 1, "Importing")

            for row in reader:
                # Normalize fields
                name = row.get("name", "")
                sku = (row.get("sku") or "").strip().lower()
                description = row.get("description", "")
                if not sku:
                    # skip rows without SKU
                    continue
                batch.append({"name": name, "sku": sku, "description": description, "active": True})

                if len(batch) >= chunk_size:
                    _upsert_batch(batch)
                    processed += len(batch)
                    batch = []
                    percent = _calc_percent(processed, total_rows)
                    set_progress(task_id, percent, "Importing")
                    logger.info("Imported %d rows, percent=%s", processed, percent)

            # last batch
            if batch:
                _upsert_batch(batch)
                processed += len(batch)
                percent = _calc_percent(processed, total_rows)
                set_progress(task_id, percent, "Importing")

        set_progress(task_id, 100, "Completed")
        logger.info("Import completed: processed %d rows", processed)
        # delete file
        try:
            os.remove(file_path)
        except Exception:
            logger.warning("Failed to delete temp file: %s", file_path)

    except Exception as exc:
        logger.exception("Import failed: %s", exc)
        set_progress(task_id, 0, "Failed", detail=str(exc))
        try:
            os.remove(file_path)
        except Exception:
            pass
        raise


def _calc_percent(processed: int, total: int) -> int:
    if total <= 0:
        # Unknown total: use heuristic
        return min(99, int(processed / 1000))
    return min(100, int((processed / max(1, total)) * 100))


# def _upsert_batch(rows: List[dict]):
#     session: Session = SessionLocal()
#     try:
#         # Use PostgreSQL ON CONFLICT upsert
#         stmt = pg_insert(Product.__table__).values(rows)
#         update_cols = {"name": stmt.excluded.name, "description": stmt.excluded.description, "active": stmt.excluded.active}
#         stmt = stmt.on_conflict_do_update(index_elements=[Product.__table__.c.sku], set_=update_cols)
#         session.execute(stmt)
#         session.commit()
#     except SQLAlchemyError:
#         session.rollback()
#         logger.exception("Batch upsert failed")
#         raise
#     finally:
#         session.close()


def _upsert_batch(rows: List[dict]):
    session: Session = SessionLocal()
    try:
        # Deduplicate rows by SKU within the batch (keep last occurrence)
        seen_skus = {}
        for row in rows:
            seen_skus[row['sku']] = row
        deduped_rows = list(seen_skus.values())
        
        # Use PostgreSQL ON CONFLICT upsert with deduped rows
        if deduped_rows:
            stmt = pg_insert(Product.__table__).values(deduped_rows)
            update_cols = {
                "name": stmt.excluded.name,
                "description": stmt.excluded.description,
                "active": stmt.excluded.active,
            }
            stmt = stmt.on_conflict_do_update(
                index_elements=[Product.__table__.c.sku],
                set_=update_cols,
            )
            session.execute(stmt)
            session.commit()
            logger.info("Upserted %d rows (deduped from %d)", len(deduped_rows), len(rows))
    except SQLAlchemyError as e:
        session.rollback()
        logger.exception("Batch upsert failed: %s", e)
        raise
    finally:
        session.close()