"""Cleanup job for data retention management."""
import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy import delete

from .database import SessionLocal
from .models import Metric, Notification
from .config import settings

logger = logging.getLogger(__name__)


def cleanup_old_metrics(db) -> int:
    """Delete metrics older than retention period."""
    cutoff = datetime.utcnow() - timedelta(hours=settings.metrics_retention_hours)
    
    result = db.execute(
        delete(Metric).where(Metric.timestamp < cutoff)
    )
    deleted_count = result.rowcount
    db.commit()
    
    return deleted_count


def cleanup_old_notifications(db) -> int:
    """Delete notifications older than retention period."""
    cutoff = datetime.utcnow() - timedelta(hours=settings.metrics_retention_hours)
    
    result = db.execute(
        delete(Notification).where(Notification.sent_at < cutoff)
    )
    deleted_count = result.rowcount
    db.commit()
    
    return deleted_count


async def run_cleanup_job():
    """Async task that runs cleanup periodically."""
    logger.info("Starting cleanup job")
    
    # Run every hour
    cleanup_interval = 3600
    
    while True:
        try:
            db = SessionLocal()
            try:
                metrics_deleted = cleanup_old_metrics(db)
                notifications_deleted = cleanup_old_notifications(db)
                
                if metrics_deleted > 0 or notifications_deleted > 0:
                    logger.info(
                        f"Cleanup complete: {metrics_deleted} metrics, "
                        f"{notifications_deleted} notifications deleted"
                    )
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error in cleanup job: {e}")
        
        await asyncio.sleep(cleanup_interval)
