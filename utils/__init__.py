# Poseidon Index Utils Package
"""
Utility modules for the Poseidon metadata warehouse and viewer.

Modules:
- config: Configuration settings (URLs, paths, timeouts)
- poseidon_api: HTTP client wrappers for Poseidon server API
- snapshots: Raw JSON response storage
- normalize: Schema normalization and type coercion
- warehouse: DuckDB operations (schema, upserts, dedupe)
- export: Parquet export with partitioning
- jobs: Sync job tracking for UI
- validate: Data validation checks
"""

__version__ = "0.1.0"
