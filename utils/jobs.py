"""
Sync job tracking for UI.

Provides job management for async sync operations:
- Job creation and status tracking
- Progress updates
- Log message storage
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from enum import Enum

logger = logging.getLogger(__name__)

# =============================================================================
# Job Status
# =============================================================================


class JobStatus(str, Enum):
    """Job status values."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class JobType(str, Enum):
    """Job types."""
    SYNC_PACKAGES = "sync_packages"
    SYNC_INDIVIDUALS = "sync_individuals"
    SYNC_GROUPS = "sync_groups"
    SYNC_ALL = "sync_all"
    EXPORT_PARQUET = "export_parquet"


# =============================================================================
# In-Memory Job Store
# =============================================================================

# Simple in-memory job store (for Step 1)
# In production, you might use Redis or the DuckDB sync_runs table
_job_store: Dict[str, Dict[str, Any]] = {}


def create_job(
    job_type: JobType,
    archive: Optional[str] = None,
    metadata: Dict[str, Any] = None
) -> str:
    """
    Create a new job.
    
    Args:
        job_type: Type of job
        archive: Archive name (optional)
        metadata: Additional metadata
        
    Returns:
        Job ID
    """
    import uuid
    
    job_id = str(uuid.uuid4())
    
    job = {
        "job_id": job_id,
        "job_type": job_type,
        "archive": archive,
        "status": JobStatus.PENDING,
        "created_at": datetime.utcnow().isoformat(),
        "started_at": None,
        "completed_at": None,
        "progress": 0,
        "total": 0,
        "logs": [],
        "result": None,
        "error": None,
        "metadata": metadata or {},
    }
    
    _job_store[job_id] = job
    logger.info(f"Created job {job_id}: {job_type}")
    
    return job_id


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    """Get job by ID."""
    return _job_store.get(job_id)


def update_job_status(
    job_id: str,
    status: JobStatus,
    error: str = None
) -> None:
    """Update job status."""
    job = _job_store.get(job_id)
    if not job:
        logger.warning(f"Job not found: {job_id}")
        return
    
    job["status"] = status
    
    if status == JobStatus.RUNNING:
        job["started_at"] = datetime.utcnow().isoformat()
    elif status in [JobStatus.COMPLETED, JobStatus.FAILED]:
        job["completed_at"] = datetime.utcnow().isoformat()
    
    if error:
        job["error"] = error
    
    logger.info(f"Job {job_id} status: {status}")


def update_job_progress(
    job_id: str,
    progress: int,
    total: int = None
) -> None:
    """Update job progress."""
    job = _job_store.get(job_id)
    if not job:
        return
    
    job["progress"] = progress
    if total is not None:
        job["total"] = total


def add_job_log(
    job_id: str,
    message: str,
    level: str = "info"
) -> None:
    """Add a log message to job."""
    job = _job_store.get(job_id)
    if not job:
        return
    
    log_entry = {
        "timestamp": datetime.utcnow().isoformat(),
        "level": level,
        "message": message,
    }
    
    job["logs"].append(log_entry)
    
    # Keep only last 100 log entries
    if len(job["logs"]) > 100:
        job["logs"] = job["logs"][-100:]


def set_job_result(
    job_id: str,
    result: Any
) -> None:
    """Set job result data."""
    job = _job_store.get(job_id)
    if not job:
        return
    
    job["result"] = result


def list_jobs(
    limit: int = 50,
    status: JobStatus = None
) -> List[Dict[str, Any]]:
    """
    List jobs, most recent first.
    
    Args:
        limit: Maximum number of jobs to return
        status: Filter by status (optional)
        
    Returns:
        List of job dicts
    """
    jobs = list(_job_store.values())
    
    # Filter by status
    if status:
        jobs = [j for j in jobs if j["status"] == status]
    
    # Sort by created_at descending
    jobs.sort(key=lambda x: x["created_at"], reverse=True)
    
    return jobs[:limit]


def get_active_jobs() -> List[Dict[str, Any]]:
    """Get all pending or running jobs."""
    return [
        job for job in _job_store.values()
        if job["status"] in [JobStatus.PENDING, JobStatus.RUNNING]
    ]


def cleanup_old_jobs(max_age_hours: int = 24) -> int:
    """
    Remove old completed/failed jobs.
    
    Args:
        max_age_hours: Maximum age in hours
        
    Returns:
        Number of jobs removed
    """
    from datetime import timedelta
    
    now = datetime.utcnow()
    cutoff = now - timedelta(hours=max_age_hours)
    
    to_remove = []
    for job_id, job in _job_store.items():
        if job["status"] in [JobStatus.COMPLETED, JobStatus.FAILED]:
            created_at = datetime.fromisoformat(job["created_at"])
            if created_at < cutoff:
                to_remove.append(job_id)
    
    for job_id in to_remove:
        del _job_store[job_id]
    
    if to_remove:
        logger.info(f"Cleaned up {len(to_remove)} old jobs")
    
    return len(to_remove)


# =============================================================================
# Job Execution Helpers
# =============================================================================


def get_job_summary(job_id: str) -> Dict[str, Any]:
    """
    Get a summary of job status for UI.
    
    Returns:
        Dict with status, progress, recent logs
    """
    job = get_job(job_id)
    if not job:
        return {"error": "Job not found"}
    
    return {
        "job_id": job["job_id"],
        "job_type": job["job_type"],
        "archive": job["archive"],
        "status": job["status"],
        "progress": job["progress"],
        "total": job["total"],
        "created_at": job["created_at"],
        "started_at": job["started_at"],
        "completed_at": job["completed_at"],
        "error": job["error"],
        "recent_logs": job["logs"][-10:],  # Last 10 logs
        "has_result": job["result"] is not None,
    }


def get_job_logs(
    job_id: str,
    limit: int = 50,
    since: str = None
) -> List[Dict[str, Any]]:
    """
    Get job logs.
    
    Args:
        job_id: Job ID
        limit: Maximum number of logs
        since: ISO timestamp to get logs since
        
    Returns:
        List of log entries
    """
    job = get_job(job_id)
    if not job:
        return []
    
    logs = job["logs"]
    
    # Filter by timestamp
    if since:
        logs = [
            log for log in logs
            if log["timestamp"] > since
        ]
    
    return logs[-limit:]
