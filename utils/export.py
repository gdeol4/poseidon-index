"""
Parquet export functionality.

Exports DuckDB tables to Parquet files with partitioning support.
Layout: data/parquet/{table_name}.parquet
Optional: partition by archive= and snapshot_date=
"""

import logging
from pathlib import Path
from typing import Optional, List
from datetime import datetime

import duckdb
import pandas as pd

from . import config
from . import warehouse

logger = logging.getLogger(__name__)

# =============================================================================
# Export Functions
# =============================================================================


def export_packages_parquet(
    output_path: Path = None,
    partition_by: List[str] = None,
    conn: duckdb.DuckDBPyConnection = None
) -> Path:
    """
    Export packages table to Parquet.
    
    Args:
        output_path: Output file path (default: data/parquet/packages.parquet)
        partition_by: List of columns to partition by (e.g., ['archive'])
        conn: DuckDB connection
        
    Returns:
        Path to exported file
    """
    if output_path is None:
        output_path = config.PARQUET_DIR / "packages.parquet"
    
    close_conn = conn is None
    if conn is None:
        conn = warehouse.get_connection()
    
    try:
        logger.info(f"Exporting packages to {output_path}")
        
        if partition_by:
            # Partitioned export
            partition_str = ", ".join(partition_by)
            output_dir = output_path.parent / output_path.stem
            output_dir.mkdir(parents=True, exist_ok=True)
            
            conn.execute(f"""
                COPY (SELECT * FROM packages)
                TO '{output_dir}'
                (FORMAT PARQUET, PARTITION_BY ({partition_str}))
            """)
            logger.info(f"Exported partitioned packages to {output_dir}")
            return output_dir
        else:
            # Single file export
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            conn.execute(f"""
                COPY (SELECT * FROM packages)
                TO '{output_path}'
                (FORMAT PARQUET)
            """)
            logger.info(f"Exported packages to {output_path}")
            return output_path
    
    finally:
        if close_conn:
            conn.close()


def export_individuals_parquet(
    output_path: Path = None,
    partition_by: List[str] = None,
    conn: duckdb.DuckDBPyConnection = None
) -> Path:
    """
    Export individuals table to Parquet.
    
    Args:
        output_path: Output file path (default: data/parquet/individuals.parquet)
        partition_by: List of columns to partition by
        conn: DuckDB connection
        
    Returns:
        Path to exported file/directory
    """
    if output_path is None:
        output_path = config.PARQUET_DIR / "individuals.parquet"
    
    close_conn = conn is None
    if conn is None:
        conn = warehouse.get_connection()
    
    try:
        logger.info(f"Exporting individuals to {output_path}")
        
        if partition_by:
            partition_str = ", ".join(partition_by)
            output_dir = output_path.parent / output_path.stem
            output_dir.mkdir(parents=True, exist_ok=True)
            
            conn.execute(f"""
                COPY (SELECT * FROM individuals)
                TO '{output_dir}'
                (FORMAT PARQUET, PARTITION_BY ({partition_str}))
            """)
            logger.info(f"Exported partitioned individuals to {output_dir}")
            return output_dir
        else:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            conn.execute(f"""
                COPY (SELECT * FROM individuals)
                TO '{output_path}'
                (FORMAT PARQUET)
            """)
            logger.info(f"Exported individuals to {output_path}")
            return output_path
    
    finally:
        if close_conn:
            conn.close()


def export_groups_parquet(
    output_path: Path = None,
    partition_by: List[str] = None,
    conn: duckdb.DuckDBPyConnection = None
) -> Path:
    """
    Export groups table to Parquet.
    
    Args:
        output_path: Output file path (default: data/parquet/groups.parquet)
        partition_by: List of columns to partition by
        conn: DuckDB connection
        
    Returns:
        Path to exported file/directory
    """
    if output_path is None:
        output_path = config.PARQUET_DIR / "groups.parquet"
    
    close_conn = conn is None
    if conn is None:
        conn = warehouse.get_connection()
    
    try:
        logger.info(f"Exporting groups to {output_path}")
        
        if partition_by:
            partition_str = ", ".join(partition_by)
            output_dir = output_path.parent / output_path.stem
            output_dir.mkdir(parents=True, exist_ok=True)
            
            conn.execute(f"""
                COPY (SELECT * FROM groups)
                TO '{output_dir}'
                (FORMAT PARQUET, PARTITION_BY ({partition_str}))
            """)
            logger.info(f"Exported partitioned groups to {output_dir}")
            return output_dir
        else:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            conn.execute(f"""
                COPY (SELECT * FROM groups)
                TO '{output_path}'
                (FORMAT PARQUET)
            """)
            logger.info(f"Exported groups to {output_path}")
            return output_path
    
    finally:
        if close_conn:
            conn.close()


# =============================================================================
# Latest Snapshot Exports
# =============================================================================


def export_latest_packages(
    conn: duckdb.DuckDBPyConnection = None
) -> Path:
    """
    Export only the latest snapshot of packages.
    
    Useful for creating smaller, current-state exports.
    """
    close_conn = conn is None
    if conn is None:
        conn = warehouse.get_connection()
    
    try:
        output_path = config.PARQUET_DIR / "packages_latest.parquet"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Get max snapshot_at for each package
        conn.execute(f"""
            COPY (
                WITH latest AS (
                    SELECT archive, package_name, package_version,
                           MAX(snapshot_at) as latest_snapshot
                    FROM packages
                    GROUP BY archive, package_name, package_version
                )
                SELECT p.*
                FROM packages p
                INNER JOIN latest l
                    ON p.archive = l.archive
                    AND p.package_name = l.package_name
                    AND p.package_version = l.package_version
                    AND p.snapshot_at = l.latest_snapshot
            )
            TO '{output_path}'
            (FORMAT PARQUET)
        """)
        
        logger.info(f"Exported latest packages to {output_path}")
        return output_path
    
    finally:
        if close_conn:
            conn.close()


def export_latest_individuals(
    conn: duckdb.DuckDBPyConnection = None
) -> Path:
    """Export only the latest snapshot of individuals."""
    close_conn = conn is None
    if conn is None:
        conn = warehouse.get_connection()
    
    try:
        output_path = config.PARQUET_DIR / "individuals_latest.parquet"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        conn.execute(f"""
            COPY (
                WITH latest AS (
                    SELECT archive, package_name, package_version, poseidon_id,
                           MAX(snapshot_at) as latest_snapshot
                    FROM individuals
                    GROUP BY archive, package_name, package_version, poseidon_id
                )
                SELECT i.*
                FROM individuals i
                INNER JOIN latest l
                    ON i.archive = l.archive
                    AND i.package_name = l.package_name
                    AND i.package_version = l.package_version
                    AND i.poseidon_id = l.poseidon_id
                    AND i.snapshot_at = l.latest_snapshot
            )
            TO '{output_path}'
            (FORMAT PARQUET)
        """)
        
        logger.info(f"Exported latest individuals to {output_path}")
        return output_path
    
    finally:
        if close_conn:
            conn.close()


def export_latest_groups(
    conn: duckdb.DuckDBPyConnection = None
) -> Path:
    """Export only the latest snapshot of groups."""
    close_conn = conn is None
    if conn is None:
        conn = warehouse.get_connection()
    
    try:
        output_path = config.PARQUET_DIR / "groups_latest.parquet"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        conn.execute(f"""
            COPY (
                WITH latest AS (
                    SELECT archive, package_name, package_version, group_name,
                           MAX(snapshot_at) as latest_snapshot
                    FROM groups
                    GROUP BY archive, package_name, package_version, group_name
                )
                SELECT g.*
                FROM groups g
                INNER JOIN latest l
                    ON g.archive = l.archive
                    AND g.package_name = l.package_name
                    AND g.package_version = l.package_version
                    AND g.group_name = l.group_name
                    AND g.snapshot_at = l.latest_snapshot
            )
            TO '{output_path}'
            (FORMAT PARQUET)
        """)
        
        logger.info(f"Exported latest groups to {output_path}")
        return output_path
    
    finally:
        if close_conn:
            conn.close()


# =============================================================================
# Full Export
# =============================================================================


def export_all_tables(
    partition_by: List[str] = None,
    latest_only: bool = False
) -> dict:
    """
    Export all tables to Parquet files.
    
    Args:
        partition_by: Columns to partition by (e.g., ['archive'])
        latest_only: If True, export only latest snapshots
        
    Returns:
        Dict with paths to exported files
    """
    conn = warehouse.get_connection()
    
    try:
        results = {}
        
        if latest_only:
            logger.info("Exporting latest snapshots only")
            results["packages"] = export_latest_packages(conn=conn)
            results["individuals"] = export_latest_individuals(conn=conn)
            results["groups"] = export_latest_groups(conn=conn)
        else:
            logger.info("Exporting all data")
            results["packages"] = export_packages_parquet(
                partition_by=partition_by, conn=conn
            )
            results["individuals"] = export_individuals_parquet(
                partition_by=partition_by, conn=conn
            )
            results["groups"] = export_groups_parquet(
                partition_by=partition_by, conn=conn
            )
        
        logger.info("All exports completed")
        return results
    
    finally:
        conn.close()
