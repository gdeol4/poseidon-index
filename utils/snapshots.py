"""
Snapshot management for raw API responses.

Stores raw JSON responses exactly as received for reproducibility and auditing.
Snapshot structure: data/snapshots/{timestamp}/{archive}/{endpoint}.json
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

from . import config

logger = logging.getLogger(__name__)

# =============================================================================
# Timestamp Formatting
# =============================================================================

TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S"


def get_timestamp() -> str:
    """Get current timestamp string for snapshot directory naming."""
    return datetime.utcnow().strftime(TIMESTAMP_FORMAT)


def parse_timestamp(timestamp_str: str) -> datetime:
    """Parse a timestamp string back to datetime."""
    return datetime.strptime(timestamp_str, TIMESTAMP_FORMAT)


# =============================================================================
# Snapshot Directory Management
# =============================================================================


def get_snapshot_dir(timestamp: str = None) -> Path:
    """
    Get or create a snapshot directory for a given timestamp.
    
    Args:
        timestamp: Timestamp string (creates new if not provided)
        
    Returns:
        Path to snapshot directory
    """
    if timestamp is None:
        timestamp = get_timestamp()
    
    snapshot_dir = config.SNAPSHOTS_DIR / timestamp
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    return snapshot_dir


def get_archive_snapshot_dir(archive: str, timestamp: str = None) -> Path:
    """
    Get or create a snapshot directory for a specific archive.
    
    Args:
        archive: Archive name
        timestamp: Timestamp string (creates new if not provided)
        
    Returns:
        Path to archive snapshot directory
    """
    snapshot_dir = get_snapshot_dir(timestamp)
    archive_dir = snapshot_dir / archive
    archive_dir.mkdir(parents=True, exist_ok=True)
    return archive_dir


def list_snapshots() -> List[Dict[str, Any]]:
    """
    List all available snapshots with metadata.
    
    Returns:
        List of snapshot info dicts, sorted by timestamp (newest first)
    """
    snapshots = []
    
    if not config.SNAPSHOTS_DIR.exists():
        return snapshots
    
    for snapshot_dir in config.SNAPSHOTS_DIR.iterdir():
        if snapshot_dir.is_dir():
            try:
                timestamp = parse_timestamp(snapshot_dir.name)
                archives = [d.name for d in snapshot_dir.iterdir() if d.is_dir()]
                
                # Count files
                file_count = sum(
                    len(list((snapshot_dir / a).glob("*.json")))
                    for a in archives
                )
                
                snapshots.append({
                    "timestamp": snapshot_dir.name,
                    "datetime": timestamp,
                    "archives": archives,
                    "file_count": file_count,
                    "path": str(snapshot_dir),
                })
            except ValueError:
                # Skip directories that don't match timestamp format
                logger.warning(f"Skipping invalid snapshot directory: {snapshot_dir}")
    
    # Sort by datetime, newest first
    snapshots.sort(key=lambda x: x["datetime"], reverse=True)
    return snapshots


def get_latest_snapshot() -> Optional[Dict[str, Any]]:
    """
    Get the most recent snapshot info.
    
    Returns:
        Snapshot info dict or None if no snapshots exist
    """
    snapshots = list_snapshots()
    return snapshots[0] if snapshots else None


# =============================================================================
# Snapshot Writing
# =============================================================================


def write_snapshot(
    data: Dict[str, Any],
    archive: str,
    endpoint: str,
    timestamp: str = None
) -> Path:
    """
    Write raw API response to snapshot file.
    
    Args:
        data: Raw JSON response data
        archive: Archive name
        endpoint: Endpoint name ('packages', 'individuals', 'groups', 'bibliography')
        timestamp: Timestamp string (creates new if not provided)
        
    Returns:
        Path to written snapshot file
    """
    archive_dir = get_archive_snapshot_dir(archive, timestamp)
    snapshot_file = archive_dir / f"{endpoint}.json"
    
    # Add metadata wrapper
    snapshot_data = {
        "metadata": {
            "archive": archive,
            "endpoint": endpoint,
            "snapshot_at": datetime.utcnow().isoformat(),
            "source_url": config.get_endpoint_url(endpoint, archive),
        },
        "response": data,
    }
    
    with open(snapshot_file, 'w', encoding='utf-8') as f:
        json.dump(snapshot_data, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Written snapshot: {snapshot_file}")
    return snapshot_file


def write_packages_snapshot(
    response: Dict[str, Any],
    timestamp: str = None
) -> Path:
    """Write packages API response to snapshot."""
    return write_snapshot(
        data=response.get("raw_response", response),
        archive=response["archive"],
        endpoint="packages",
        timestamp=timestamp
    )


def write_individuals_snapshot(
    response: Dict[str, Any],
    timestamp: str = None
) -> Path:
    """Write individuals API response to snapshot."""
    return write_snapshot(
        data=response.get("raw_response", response),
        archive=response["archive"],
        endpoint="individuals",
        timestamp=timestamp
    )


def write_groups_snapshot(
    response: Dict[str, Any],
    timestamp: str = None
) -> Path:
    """Write groups API response to snapshot."""
    return write_snapshot(
        data=response.get("raw_response", response),
        archive=response["archive"],
        endpoint="groups",
        timestamp=timestamp
    )


# =============================================================================
# Snapshot Reading
# =============================================================================


def read_snapshot(
    archive: str,
    endpoint: str,
    timestamp: str
) -> Optional[Dict[str, Any]]:
    """
    Read a snapshot file.
    
    Args:
        archive: Archive name
        endpoint: Endpoint name
        timestamp: Timestamp string
        
    Returns:
        Snapshot data dict or None if not found
    """
    archive_dir = get_archive_snapshot_dir(archive, timestamp)
    snapshot_file = archive_dir / f"{endpoint}.json"
    
    if not snapshot_file.exists():
        logger.warning(f"Snapshot not found: {snapshot_file}")
        return None
    
    with open(snapshot_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def read_latest_snapshot(archive: str, endpoint: str) -> Optional[Dict[str, Any]]:
    """
    Read the latest snapshot for an archive/endpoint.
    
    Args:
        archive: Archive name
        endpoint: Endpoint name
        
    Returns:
        Snapshot data dict or None if no snapshots exist
    """
    latest = get_latest_snapshot()
    if latest is None:
        return None
    
    return read_snapshot(archive, endpoint, latest["timestamp"])


# =============================================================================
# Bulk Snapshot Operations
# =============================================================================


def create_full_snapshot(timestamp: str = None) -> Dict[str, Any]:
    """
    Create snapshots for all archives and all endpoints.
    
    This is useful for creating a complete backup before warehouse updates.
    
    Args:
        timestamp: Timestamp string (creates new if not provided)
        
    Returns:
        Summary of snapshot creation with paths and any errors
    """
    from . import poseidon_api
    
    if timestamp is None:
        timestamp = get_timestamp()
    
    results = {
        "timestamp": timestamp,
        "snapshots": [],
        "errors": [],
    }
    
    for archive in config.ARCHIVES:
        # Packages
        try:
            response = poseidon_api.fetch_packages(archive)
            path = write_packages_snapshot(response, timestamp)
            results["snapshots"].append({
                "archive": archive,
                "endpoint": "packages",
                "path": str(path),
                "count": len(response["data"]),
            })
        except Exception as e:
            logger.error(f"Error fetching packages from {archive}: {e}")
            results["errors"].append({
                "archive": archive,
                "endpoint": "packages",
                "error": str(e),
            })
        
        # Individuals
        try:
            response = poseidon_api.fetch_individuals(archive)
            path = write_individuals_snapshot(response, timestamp)
            results["snapshots"].append({
                "archive": archive,
                "endpoint": "individuals",
                "path": str(path),
                "count": len(response["data"]),
            })
        except Exception as e:
            logger.error(f"Error fetching individuals from {archive}: {e}")
            results["errors"].append({
                "archive": archive,
                "endpoint": "individuals",
                "error": str(e),
            })
        
        # Groups
        try:
            response = poseidon_api.fetch_groups(archive)
            path = write_groups_snapshot(response, timestamp)
            results["snapshots"].append({
                "archive": archive,
                "endpoint": "groups",
                "path": str(path),
                "count": len(response["data"]),
            })
        except Exception as e:
            logger.error(f"Error fetching groups from {archive}: {e}")
            results["errors"].append({
                "archive": archive,
                "endpoint": "groups",
                "error": str(e),
            })
    
    return results
