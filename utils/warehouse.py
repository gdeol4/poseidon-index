"""
DuckDB warehouse operations.

Handles:
- Schema creation
- Upserts and deduplication
- Sync run tracking
- Query helpers
"""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
import json

import duckdb
import pandas as pd

from . import config

logger = logging.getLogger(__name__)

# =============================================================================
# Connection Management
# =============================================================================


def get_connection() -> duckdb.DuckDBPyConnection:
    """
    Get a connection to the DuckDB warehouse.
    
    Returns:
        DuckDB connection
    """
    conn = duckdb.connect(str(config.WAREHOUSE_PATH))
    
    # Configure connection
    conn.execute(f"SET threads TO {config.DUCKDB_THREADS}")
    conn.execute(f"SET memory_limit = '{config.DUCKDB_MEMORY_LIMIT}'")
    
    return conn


# =============================================================================
# Schema Creation
# =============================================================================


def create_tables(conn: duckdb.DuckDBPyConnection = None) -> None:
    """
    Create all warehouse tables if they don't exist.
    
    Tables:
    - packages: Package-level metadata
    - individuals: Individual/janno-level metadata
    - groups: Group definitions
    - sync_runs: Sync job provenance
    
    Args:
        conn: DuckDB connection (creates new if not provided)
    """
    close_conn = conn is None
    if conn is None:
        conn = get_connection()
    
    try:
        # Packages table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS packages (
                -- Standard tracking columns
                archive VARCHAR NOT NULL,
                snapshot_at TIMESTAMP NOT NULL,
                source_endpoint VARCHAR NOT NULL,
                
                -- Package identifiers
                package_name VARCHAR NOT NULL,
                package_version VARCHAR NOT NULL,
                is_latest BOOLEAN,
                
                -- Metadata
                last_modified VARCHAR,
                description TEXT,
                poseidon_version VARCHAR,
                nr_individuals INTEGER,
                
                -- Forward compatibility
                raw_json TEXT,
                
                -- Primary key
                PRIMARY KEY (archive, package_name, package_version, snapshot_at)
            )
        """)
        
        # Individuals table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS individuals (
                -- Standard tracking columns
                archive VARCHAR NOT NULL,
                snapshot_at TIMESTAMP NOT NULL,
                source_endpoint VARCHAR NOT NULL,
                
                -- Core identifiers (mandatory in Poseidon)
                poseidon_id VARCHAR NOT NULL,
                group_names VARCHAR[],  -- List of group names
                primary_group_name VARCHAR,
                genetic_sex VARCHAR,
                
                -- Package info
                package_name VARCHAR NOT NULL,
                package_version VARCHAR NOT NULL,
                is_latest BOOLEAN,
                
                -- Additional janno columns (common ones, explicitly typed)
                alternative_ids VARCHAR[],
                collection_id VARCHAR,
                country VARCHAR,
                country_iso VARCHAR,
                location VARCHAR,
                site VARCHAR,
                latitude DOUBLE,
                longitude DOUBLE,
                date_type VARCHAR,
                date_c14_labnr VARCHAR[],
                date_c14_uncal_bp INTEGER[],
                date_c14_uncal_bp_err INTEGER[],
                date_bc_ad_start INTEGER,
                date_bc_ad_median INTEGER,
                date_bc_ad_stop INTEGER,
                mt_haplogroup VARCHAR,
                y_haplogroup VARCHAR,
                nr_snps INTEGER,
                coverage_on_target_snps DOUBLE,
                endogenous DOUBLE,
                damage DOUBLE,
                contamination VARCHAR[],
                publication VARCHAR[],
                
                -- Forward compatibility (stores all additional columns as JSON)
                raw_json TEXT,
                
                -- Primary key
                PRIMARY KEY (archive, package_name, package_version, poseidon_id, snapshot_at)
            )
        """)
        
        # Groups table
        conn.execute("""
            CREATE TABLE IF NOT EXISTS groups (
                -- Standard tracking columns
                archive VARCHAR NOT NULL,
                snapshot_at TIMESTAMP NOT NULL,
                source_endpoint VARCHAR NOT NULL,
                
                -- Core identifier
                group_name VARCHAR NOT NULL,
                
                -- Package info
                package_name VARCHAR NOT NULL,
                package_version VARCHAR NOT NULL,
                is_latest BOOLEAN,
                
                -- Metadata
                nr_individuals INTEGER,
                
                -- Forward compatibility
                raw_json TEXT,
                
                -- Primary key
                PRIMARY KEY (archive, package_name, package_version, group_name, snapshot_at)
            )
        """)
        
        # Sync runs table (provenance)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sync_runs (
                -- Run identification
                run_id VARCHAR PRIMARY KEY,
                run_type VARCHAR NOT NULL,  -- 'full', 'packages', 'individuals', 'groups'
                archive VARCHAR,  -- NULL means all archives
                
                -- Timing
                started_at TIMESTAMP NOT NULL,
                completed_at TIMESTAMP,
                duration_seconds DOUBLE,
                
                -- Status
                status VARCHAR NOT NULL,  -- 'running', 'completed', 'failed'
                
                -- Results
                packages_count INTEGER DEFAULT 0,
                individuals_count INTEGER DEFAULT 0,
                groups_count INTEGER DEFAULT 0,
                
                -- Errors/warnings
                error_message TEXT,
                warnings TEXT[],
                
                -- Snapshot info
                snapshot_timestamp VARCHAR,
                snapshot_paths TEXT[],
                
                -- Validation results
                validation_report TEXT  -- JSON
            )
        """)
        
        logger.info("All tables created/verified")
        
    finally:
        if close_conn:
            conn.close()


# =============================================================================
# Upsert Operations
# =============================================================================


def upsert_packages(
    packages: List[Dict[str, Any]],
    conn: duckdb.DuckDBPyConnection = None
) -> int:
    """
    Upsert packages into warehouse.
    
    Uses INSERT OR REPLACE to handle duplicates.
    
    Args:
        packages: List of normalized package records
        conn: DuckDB connection (creates new if not provided)
        
    Returns:
        Number of packages upserted
    """
    if not packages:
        return 0
    
    close_conn = conn is None
    if conn is None:
        conn = get_connection()
    
    try:
        # Convert to DataFrame
        df = pd.DataFrame(packages)
        
        # Insert (replace if exists)
        conn.execute("INSERT OR REPLACE INTO packages SELECT * FROM df")
        
        logger.info(f"Upserted {len(packages)} packages")
        return len(packages)
        
    finally:
        if close_conn:
            conn.close()


def upsert_individuals(
    individuals: List[Dict[str, Any]],
    conn: duckdb.DuckDBPyConnection = None
) -> int:
    """
    Upsert individuals into warehouse.
    
    Args:
        individuals: List of normalized individual records
        conn: DuckDB connection
        
    Returns:
        Number of individuals upserted
    """
    if not individuals:
        return 0
    
    close_conn = conn is None
    if conn is None:
        conn = get_connection()
    
    try:
        df = pd.DataFrame(individuals)
        
        # Ensure list columns are properly formatted
        if 'group_names' in df.columns:
            df['group_names'] = df['group_names'].apply(
                lambda x: x if isinstance(x, list) else []
            )
        
        conn.execute("INSERT OR REPLACE INTO individuals SELECT * FROM df")
        
        logger.info(f"Upserted {len(individuals)} individuals")
        return len(individuals)
        
    finally:
        if close_conn:
            conn.close()


def upsert_groups(
    groups: List[Dict[str, Any]],
    conn: duckdb.DuckDBPyConnection = None
) -> int:
    """
    Upsert groups into warehouse.
    
    Args:
        groups: List of normalized group records
        conn: DuckDB connection
        
    Returns:
        Number of groups upserted
    """
    if not groups:
        return 0
    
    close_conn = conn is None
    if conn is None:
        conn = get_connection()
    
    try:
        df = pd.DataFrame(groups)
        conn.execute("INSERT OR REPLACE INTO groups SELECT * FROM df")
        
        logger.info(f"Upserted {len(groups)} groups")
        return len(groups)
        
    finally:
        if close_conn:
            conn.close()


# =============================================================================
# Sync Run Tracking
# =============================================================================


def start_sync_run(
    run_type: str,
    archive: Optional[str] = None,
    conn: duckdb.DuckDBPyConnection = None
) -> str:
    """
    Record the start of a sync run.
    
    Args:
        run_type: Type of sync ('full', 'packages', 'individuals', 'groups')
        archive: Archive name (None for all archives)
        conn: DuckDB connection
        
    Returns:
        Run ID (UUID)
    """
    import uuid
    
    close_conn = conn is None
    if conn is None:
        conn = get_connection()
    
    try:
        run_id = str(uuid.uuid4())
        started_at = datetime.utcnow()
        
        conn.execute("""
            INSERT INTO sync_runs (
                run_id, run_type, archive, started_at, status
            ) VALUES (?, ?, ?, ?, 'running')
        """, [run_id, run_type, archive, started_at])
        
        logger.info(f"Started sync run: {run_id} (type={run_type}, archive={archive})")
        return run_id
        
    finally:
        if close_conn:
            conn.close()


def complete_sync_run(
    run_id: str,
    packages_count: int = 0,
    individuals_count: int = 0,
    groups_count: int = 0,
    snapshot_timestamp: str = None,
    snapshot_paths: List[str] = None,
    validation_report: Dict[str, Any] = None,
    warnings: List[str] = None,
    conn: duckdb.DuckDBPyConnection = None
) -> None:
    """
    Record the completion of a sync run.
    
    Args:
        run_id: Run ID
        packages_count: Number of packages synced
        individuals_count: Number of individuals synced
        groups_count: Number of groups synced
        snapshot_timestamp: Snapshot timestamp string
        snapshot_paths: List of snapshot file paths
        validation_report: Validation report dict
        warnings: List of warning messages
        conn: DuckDB connection
    """
    close_conn = conn is None
    if conn is None:
        conn = get_connection()
    
    try:
        completed_at = datetime.utcnow()
        
        # Get start time to calculate duration
        result = conn.execute(
            "SELECT started_at FROM sync_runs WHERE run_id = ?",
            [run_id]
        ).fetchone()
        
        if result:
            started_at = result[0]
            duration = (completed_at - started_at).total_seconds()
        else:
            duration = None
        
        # Prepare validation report JSON
        validation_json = json.dumps(validation_report) if validation_report else None
        
        conn.execute("""
            UPDATE sync_runs
            SET completed_at = ?,
                duration_seconds = ?,
                status = 'completed',
                packages_count = ?,
                individuals_count = ?,
                groups_count = ?,
                snapshot_timestamp = ?,
                snapshot_paths = ?,
                validation_report = ?,
                warnings = ?
            WHERE run_id = ?
        """, [
            completed_at, duration,
            packages_count, individuals_count, groups_count,
            snapshot_timestamp, snapshot_paths,
            validation_json, warnings,
            run_id
        ])
        
        logger.info(f"Completed sync run: {run_id} (duration={duration:.2f}s)")
        
    finally:
        if close_conn:
            conn.close()


def fail_sync_run(
    run_id: str,
    error_message: str,
    conn: duckdb.DuckDBPyConnection = None
) -> None:
    """Record a sync run failure."""
    close_conn = conn is None
    if conn is None:
        conn = get_connection()
    
    try:
        completed_at = datetime.utcnow()
        
        conn.execute("""
            UPDATE sync_runs
            SET completed_at = ?,
                status = 'failed',
                error_message = ?
            WHERE run_id = ?
        """, [completed_at, error_message, run_id])
        
        logger.error(f"Failed sync run: {run_id} - {error_message}")
        
    finally:
        if close_conn:
            conn.close()


# =============================================================================
# Query Helpers
# =============================================================================


def get_latest_sync_runs(limit: int = 10) -> List[Dict[str, Any]]:
    """Get the most recent sync runs."""
    conn = get_connection()
    try:
        df = conn.execute("""
            SELECT *
            FROM sync_runs
            ORDER BY started_at DESC
            LIMIT ?
        """, [limit]).df()
        
        return df.to_dict('records')
    finally:
        conn.close()


def get_archive_stats(archive: str = None) -> Dict[str, Any]:
    """
    Get statistics for an archive.
    
    Args:
        archive: Archive name (None for all)
        
    Returns:
        Dict with counts and stats
    """
    conn = get_connection()
    try:
        where_clause = f"WHERE archive = '{archive}'" if archive else ""
        
        # Get latest snapshot for each archive
        latest_packages = conn.execute(f"""
            SELECT archive, COUNT(*) as count
            FROM packages
            {where_clause}
            GROUP BY archive
        """).df()
        
        latest_individuals = conn.execute(f"""
            SELECT archive, COUNT(*) as count
            FROM individuals
            {where_clause}
            GROUP BY archive
        """).df()
        
        latest_groups = conn.execute(f"""
            SELECT archive, COUNT(*) as count
            FROM groups
            {where_clause}
            GROUP BY archive
        """).df()
        
        return {
            "packages": latest_packages.to_dict('records'),
            "individuals": latest_individuals.to_dict('records'),
            "groups": latest_groups.to_dict('records'),
        }
    finally:
        conn.close()


def query_packages(
    archive: str = None,
    limit: int = 100,
    offset: int = 0,
    search: str = None,
    latest: Optional[bool] = None,
) -> pd.DataFrame:
    """Query packages with pagination and filters."""
    conn = get_connection()
    try:
        conditions = []
        params: List[Any] = []

        if archive:
            conditions.append("archive = ?")
            params.append(archive)
        if search:
            conditions.append("LOWER(package_name) LIKE LOWER(?)")
            params.append(f"%{search}%")
        if latest is not None:
            conditions.append("is_latest = ?")
            params.append(bool(latest))

        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        query = f"""
            SELECT *
            FROM packages
            {where_clause}
            ORDER BY archive, package_name, package_version DESC
            LIMIT ? OFFSET ?
        """

        df = conn.execute(query, params + [limit, offset]).df()
        return df
    finally:
        conn.close()


def query_individuals(
    archive: str = None,
    package_name: str = None,
    group_name: str = None,
    genetic_sex: str = None,
    country: str = None,
    date_start: Optional[int] = None,
    date_stop: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> pd.DataFrame:
    """Query individuals with filters and pagination."""
    conn = get_connection()
    try:
        conditions: List[str] = []
        params: List[Any] = []

        if archive:
            conditions.append("archive = ?")
            params.append(archive)
        if package_name:
            conditions.append("package_name = ?")
            params.append(package_name)
        if group_name:
            # primary_group_name is a scalar; group_names is array
            conditions.append("(primary_group_name = ? OR list_contains(group_names, ?))")
            params.extend([group_name, group_name])
        if genetic_sex:
            conditions.append("genetic_sex = ?")
            params.append(genetic_sex)
        if country:
            conditions.append("LOWER(country) LIKE LOWER(?)")
            params.append(f"%{country}%")
        if date_start is not None:
            conditions.append("date_bc_ad_median >= ?")
            params.append(int(date_start))
        if date_stop is not None:
            conditions.append("date_bc_ad_median <= ?")
            params.append(int(date_stop))

        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        query = f"""
            SELECT *
            FROM individuals
            {where_clause}
            ORDER BY archive, package_name, poseidon_id
            LIMIT ? OFFSET ?
        """

        df = conn.execute(query, params + [limit, offset]).df()
        return df
    finally:
        conn.close()

def count_packages(
    archive: str = None,
    search: str = None,
    latest: Optional[bool] = None,
) -> int:
    """Count packages matching filters."""
    conn = get_connection()
    try:
        conditions = []
        params: List[Any] = []
        if archive:
            conditions.append("archive = ?")
            params.append(archive)
        if search:
            conditions.append("LOWER(package_name) LIKE LOWER(?)")
            params.append(f"%{search}%")
        if latest is not None:
            conditions.append("is_latest = ?")
            params.append(bool(latest))
        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        query = f"SELECT COUNT(*) FROM packages {where_clause}"
        return int(conn.execute(query, params).fetchone()[0])
    finally:
        conn.close()

def count_individuals(
    archive: str = None,
    package_name: str = None,
    group_name: str = None,
    genetic_sex: str = None,
    country: str = None,
    date_start: Optional[int] = None,
    date_stop: Optional[int] = None,
) -> int:
    """Count individuals matching filters."""
    conn = get_connection()
    try:
        conditions: List[str] = []
        params: List[Any] = []
        if archive:
            conditions.append("archive = ?")
            params.append(archive)
        if package_name:
            conditions.append("package_name = ?")
            params.append(package_name)
        if group_name:
            conditions.append("(primary_group_name = ? OR list_contains(group_names, ?))")
            params.extend([group_name, group_name])
        if genetic_sex:
            conditions.append("genetic_sex = ?")
            params.append(genetic_sex)
        if country:
            conditions.append("LOWER(country) LIKE LOWER(?)")
            params.append(f"%{country}%")
        if date_start is not None:
            conditions.append("date_bc_ad_median >= ?")
            params.append(int(date_start))
        if date_stop is not None:
            conditions.append("date_bc_ad_median <= ?")
            params.append(int(date_stop))
        where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        query = f"SELECT COUNT(*) FROM individuals {where_clause}"
        return int(conn.execute(query, params).fetchone()[0])
    finally:
        conn.close()

def get_individuals_stats(archive: str = None) -> Dict[str, Any]:
    """Return counts by archive and sex for individuals."""
    conn = get_connection()
    try:
        params: List[Any] = []
        where_clause = ""
        if archive:
            where_clause = "WHERE archive = ?"
            params.append(archive)

        by_archive = conn.execute(
            f"SELECT archive, COUNT(*) AS count FROM individuals {where_clause} GROUP BY archive",
            params
        ).df().to_dict('records')

        by_sex = conn.execute(
            f"SELECT genetic_sex AS sex, COUNT(*) AS count FROM individuals {where_clause} GROUP BY genetic_sex",
            params
        ).df().to_dict('records')

        total = conn.execute(
            f"SELECT COUNT(*) FROM individuals {where_clause}", params
        ).fetchone()[0]

        return {"by_archive": by_archive, "by_sex": by_sex, "total": int(total)}
    finally:
        conn.close()
