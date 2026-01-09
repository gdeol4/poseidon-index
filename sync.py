"""
Sync operations for fetching and storing Poseidon metadata.

Orchestrates:
- API fetching
- Snapshot creation
- Normalization
- Validation
- Warehouse loading
- Parquet export
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime

from utils import (
    config,
    poseidon_api,
    snapshots,
    normalize,
    warehouse,
    validate,
    export,
    jobs,
)

logger = logging.getLogger(__name__)

# =============================================================================
# Sync Functions
# =============================================================================


def sync_packages(archive: str = None, job_id: str = None) -> Dict[str, Any]:
    """
    Sync packages for an archive.
    
    Args:
        archive: Archive name (None for default)
        job_id: Job ID for progress tracking
        
    Returns:
        Dict with sync results
    """
    archive = archive or config.DEFAULT_ARCHIVE
    timestamp = snapshots.get_timestamp()
    
    if job_id:
        jobs.add_job_log(job_id, f"Fetching packages from {archive}")
    
    # Fetch from API
    response = poseidon_api.fetch_packages(archive)
    
    if job_id:
        jobs.add_job_log(job_id, f"Received {len(response['data'])} packages")
    
    # Save snapshot
    snapshot_path = snapshots.write_packages_snapshot(response, timestamp)
    
    if job_id:
        jobs.add_job_log(job_id, f"Saved snapshot: {snapshot_path.name}")
    
    # Normalize
    snapshot_at = datetime.utcnow()
    normalized = normalize.normalize_packages_batch(
        response['data'], archive, snapshot_at
    )
    
    if job_id:
        jobs.add_job_log(job_id, f"Normalized {len(normalized)} packages")
    
    # Validate
    validation = validate.validate_packages_batch(normalized)
    
    if job_id:
        jobs.add_job_log(
            job_id,
            f"Validation: {validation['valid']} valid, {validation['invalid']} invalid"
        )
    
    # Load into warehouse
    count = warehouse.upsert_packages(normalized)
    
    if job_id:
        jobs.add_job_log(job_id, f"Loaded {count} packages into warehouse")
        jobs.update_job_progress(job_id, count, len(normalized))
    
    return {
        "archive": archive,
        "timestamp": timestamp,
        "fetched": len(response['data']),
        "normalized": len(normalized),
        "loaded": count,
        "validation": validation,
        "snapshot_path": str(snapshot_path),
    }


def sync_individuals(archive: str = None, job_id: str = None) -> Dict[str, Any]:
    """
    Sync individuals for an archive.
    
    Args:
        archive: Archive name
        job_id: Job ID for progress tracking
        
    Returns:
        Dict with sync results
    """
    archive = archive or config.DEFAULT_ARCHIVE
    timestamp = snapshots.get_timestamp()
    
    if job_id:
        jobs.add_job_log(job_id, f"Fetching individuals from {archive}")
    
    # Fetch from API
    response = poseidon_api.fetch_individuals(archive)
    
    if job_id:
        jobs.add_job_log(job_id, f"Received {len(response['data'])} individuals")
    
    # Save snapshot
    snapshot_path = snapshots.write_individuals_snapshot(response, timestamp)
    
    if job_id:
        jobs.add_job_log(job_id, f"Saved snapshot: {snapshot_path.name}")
    
    # Normalize
    snapshot_at = datetime.utcnow()
    normalized = normalize.normalize_individuals_batch(
        response['data'], archive, snapshot_at
    )
    
    if job_id:
        jobs.add_job_log(job_id, f"Normalized {len(normalized)} individuals")
    
    # Validate
    validation = validate.validate_individuals_batch(normalized)
    
    if job_id:
        msg = (
            f"Validation: {validation['valid']} valid, "
            f"{validation['invalid']} invalid, "
            f"{len(validation['duplicates'])} duplicate keys"
        )
        jobs.add_job_log(job_id, msg)
    
    # Load into warehouse
    count = warehouse.upsert_individuals(normalized)
    
    if job_id:
        jobs.add_job_log(job_id, f"Loaded {count} individuals into warehouse")
        jobs.update_job_progress(job_id, count, len(normalized))
    
    return {
        "archive": archive,
        "timestamp": timestamp,
        "fetched": len(response['data']),
        "normalized": len(normalized),
        "loaded": count,
        "validation": validation,
        "snapshot_path": str(snapshot_path),
    }


def sync_groups(archive: str = None, job_id: str = None) -> Dict[str, Any]:
    """
    Sync groups for an archive.
    
    Args:
        archive: Archive name
        job_id: Job ID for progress tracking
        
    Returns:
        Dict with sync results
    """
    archive = archive or config.DEFAULT_ARCHIVE
    timestamp = snapshots.get_timestamp()
    
    if job_id:
        jobs.add_job_log(job_id, f"Fetching groups from {archive}")
    
    # Fetch from API
    response = poseidon_api.fetch_groups(archive)
    
    if job_id:
        jobs.add_job_log(job_id, f"Received {len(response['data'])} groups")
    
    # Save snapshot
    snapshot_path = snapshots.write_groups_snapshot(response, timestamp)
    
    if job_id:
        jobs.add_job_log(job_id, f"Saved snapshot: {snapshot_path.name}")
    
    # Normalize
    snapshot_at = datetime.utcnow()
    normalized = normalize.normalize_groups_batch(
        response['data'], archive, snapshot_at
    )
    
    if job_id:
        jobs.add_job_log(job_id, f"Normalized {len(normalized)} groups")
    
    # Validate
    validation = validate.validate_groups_batch(normalized)
    
    if job_id:
        jobs.add_job_log(
            job_id,
            f"Validation: {validation['valid']} valid, {validation['invalid']} invalid"
        )
    
    # Load into warehouse
    count = warehouse.upsert_groups(normalized)
    
    if job_id:
        jobs.add_job_log(job_id, f"Loaded {count} groups into warehouse")
        jobs.update_job_progress(job_id, count, len(normalized))
    
    return {
        "archive": archive,
        "timestamp": timestamp,
        "fetched": len(response['data']),
        "normalized": len(normalized),
        "loaded": count,
        "validation": validation,
        "snapshot_path": str(snapshot_path),
    }


def sync_archive(archive: str, job_id: str = None) -> Dict[str, Any]:
    """
    Sync all endpoints (packages, individuals, groups) for an archive.
    
    Args:
        archive: Archive name
        job_id: Job ID for progress tracking
        
    Returns:
        Dict with sync results for all endpoints
    """
    if job_id:
        jobs.add_job_log(job_id, f"Starting full sync for {archive}")
    
    # Start warehouse sync run
    run_id = warehouse.start_sync_run("full", archive)
    
    results = {
        "archive": archive,
        "run_id": run_id,
        "packages": None,
        "individuals": None,
        "groups": None,
    }
    
    try:
        # Sync packages
        results["packages"] = sync_packages(archive, job_id)
        
        # Sync individuals
        results["individuals"] = sync_individuals(archive, job_id)
        
        # Sync groups
        results["groups"] = sync_groups(archive, job_id)
        
        # Complete warehouse sync run
        warehouse.complete_sync_run(
            run_id,
            packages_count=results["packages"]["loaded"],
            individuals_count=results["individuals"]["loaded"],
            groups_count=results["groups"]["loaded"],
            snapshot_timestamp=results["packages"]["timestamp"],
        )
        
        if job_id:
            jobs.add_job_log(job_id, f"Full sync completed for {archive}")
        
        # Export to Parquet
        if job_id:
            jobs.add_job_log(job_id, "Exporting to Parquet...")
        
        export_results = export.export_all_tables(latest_only=True)
        results["exports"] = {k: str(v) for k, v in export_results.items()}
        
        if job_id:
            jobs.add_job_log(job_id, "Export completed")
        
    except Exception as e:
        warehouse.fail_sync_run(run_id, str(e))
        raise
    
    return results


def sync_all_archives(job_id: str = None) -> Dict[str, Any]:
    """
    Sync all archives.
    
    Args:
        job_id: Job ID for progress tracking
        
    Returns:
        Dict with sync results for all archives
    """
    if job_id:
        jobs.add_job_log(job_id, "Starting sync for all archives")
    
    results = {}
    
    for i, archive in enumerate(config.ARCHIVES):
        if job_id:
            jobs.add_job_log(job_id, f"Syncing archive {i+1}/{len(config.ARCHIVES)}: {archive}")
        
        try:
            results[archive] = sync_archive(archive, job_id)
        except Exception as e:
            logger.error(f"Failed to sync {archive}: {e}")
            results[archive] = {"error": str(e)}
            if job_id:
                jobs.add_job_log(job_id, f"Error syncing {archive}: {e}", "error")
    
    if job_id:
        jobs.add_job_log(job_id, "All archives synced")
    
    return results
