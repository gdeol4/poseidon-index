"""
Configuration settings for the Poseidon Index system.

Contains base URLs, archive names, file paths, and timeouts.
"""

import os
from pathlib import Path

# =============================================================================
# Base Paths
# =============================================================================

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent.absolute()

# Data directories
DATA_DIR = PROJECT_ROOT / "data"
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
PARQUET_DIR = DATA_DIR / "parquet"

# DuckDB warehouse file
WAREHOUSE_PATH = DATA_DIR / "warehouse.duckdb"

# =============================================================================
# Poseidon Server Configuration
# =============================================================================

# Base URL for Poseidon server API
POSEIDON_SERVER_URL = "https://server.poseidon-adna.org"

# Available archives
ARCHIVES = [
    "community-archive",
    "minotaur-archive",
    "aadr-archive",
]

# Default archive (used when none specified)
DEFAULT_ARCHIVE = "community-archive"

# =============================================================================
# API Endpoints
# =============================================================================

# Endpoint paths (relative to base URL)
ENDPOINTS = {
    "packages": "/packages",
    "individuals": "/individuals",
    "groups": "/groups",
    "bibliography": "/bibliography",
}

# =============================================================================
# HTTP Client Settings
# =============================================================================

# Request timeout in seconds
REQUEST_TIMEOUT = 60

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds

# User agent for requests
USER_AGENT = "Poseidon-Index/0.1.0 (Python; Data Warehouse)"

# =============================================================================
# Additional Janno Columns to Fetch
# =============================================================================

# Core mandatory columns (always present in API response)
CORE_JANNO_COLUMNS = [
    "Poseidon_ID",
    "Group_Name",
    "Genetic_Sex",
]

# Additional columns to request from the individuals endpoint
# Using "ALL" to get all available janno columns
ADDITIONAL_JANNO_COLUMNS = "ALL"

# =============================================================================
# DuckDB Settings
# =============================================================================

# Connection settings
DUCKDB_THREADS = 4
DUCKDB_MEMORY_LIMIT = "2GB"

# =============================================================================
# Helper Functions
# =============================================================================


def get_endpoint_url(endpoint: str, archive: str = None) -> str:
    """
    Build full URL for an API endpoint.
    
    Args:
        endpoint: Endpoint name ('packages', 'individuals', 'groups', 'bibliography')
        archive: Archive name (optional, defaults to community-archive)
        
    Returns:
        Full URL with archive parameter if specified
    """
    if endpoint not in ENDPOINTS:
        raise ValueError(f"Unknown endpoint: {endpoint}. Valid: {list(ENDPOINTS.keys())}")
    
    url = f"{POSEIDON_SERVER_URL}{ENDPOINTS[endpoint]}"
    
    if archive and archive != DEFAULT_ARCHIVE:
        url = f"{url}?archive={archive}"
    
    return url


def get_individuals_url(archive: str = None, additional_columns: str = None) -> str:
    """
    Build URL for individuals endpoint with optional additional columns.
    
    Args:
        archive: Archive name (optional)
        additional_columns: Comma-separated list of additional janno columns or "ALL"
        
    Returns:
        Full URL with parameters
    """
    base_url = f"{POSEIDON_SERVER_URL}{ENDPOINTS['individuals']}"
    params = []
    
    if archive and archive != DEFAULT_ARCHIVE:
        params.append(f"archive={archive}")
    
    if additional_columns:
        params.append(f"additionalJannoColumns={additional_columns}")
    
    if params:
        return f"{base_url}?{'&'.join(params)}"
    return base_url


def ensure_directories():
    """Create all required data directories if they don't exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    PARQUET_DIR.mkdir(parents=True, exist_ok=True)


# Ensure directories exist on module import
ensure_directories()
