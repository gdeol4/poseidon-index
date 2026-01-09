"""
Data normalization and schema standardization.

Handles type coercion, missing value standardization, and addition of
standard columns (archive, snapshot_at, source_endpoint).
"""

import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Union
import json

logger = logging.getLogger(__name__)

# =============================================================================
# Missing Value Standardization
# =============================================================================

# Various forms of "missing" found in the wild
MISSING_VALUES = [
    "",
    "n/a",
    "N/A",
    "na",
    "NA",
    "null",
    "NULL",
    "none",
    "None",
    "NONE",
    "-",
    ".",
]


def normalize_missing(value: Any) -> Optional[Any]:
    """
    Convert various missing value representations to None.
    
    Args:
        value: Input value
        
    Returns:
        None if value represents missing, otherwise original value
    """
    if value is None:
        return None
    
    if isinstance(value, str) and value.strip() in MISSING_VALUES:
        return None
    
    return value


# =============================================================================
# Type Coercion
# =============================================================================


def coerce_int(value: Any) -> Optional[int]:
    """Coerce value to int, return None if not possible."""
    if value is None:
        return None
    
    try:
        if isinstance(value, str):
            value = value.strip()
            if not value or value in MISSING_VALUES:
                return None
        return int(value)
    except (ValueError, TypeError):
        logger.debug(f"Could not coerce to int: {value}")
        return None


def coerce_float(value: Any) -> Optional[float]:
    """Coerce value to float, return None if not possible."""
    if value is None:
        return None
    
    try:
        if isinstance(value, str):
            value = value.strip()
            if not value or value in MISSING_VALUES:
                return None
        return float(value)
    except (ValueError, TypeError):
        logger.debug(f"Could not coerce to float: {value}")
        return None


def coerce_bool(value: Any) -> Optional[bool]:
    """Coerce value to bool, return None if not possible."""
    if value is None:
        return None
    
    if isinstance(value, bool):
        return value
    
    if isinstance(value, str):
        value = value.strip().lower()
        if value in ["true", "yes", "1", "t", "y"]:
            return True
        if value in ["false", "no", "0", "f", "n"]:
            return False
    
    return None


def coerce_string(value: Any) -> Optional[str]:
    """Coerce value to string, normalize missing."""
    if value is None:
        return None
    
    if isinstance(value, str):
        value = value.strip()
        if not value or value in MISSING_VALUES:
            return None
        return value
    
    return str(value)


# =============================================================================
# List Field Handling
# =============================================================================


def parse_list_field(value: Any, separator: str = ";") -> List[str]:
    """
    Parse list fields (multiple values separated by semicolons).
    
    Args:
        value: Input value (string with separators or list)
        separator: Field separator (default: ";")
        
    Returns:
        List of cleaned strings
    """
    if value is None:
        return []
    
    if isinstance(value, list):
        return [coerce_string(v) for v in value if normalize_missing(v) is not None]
    
    if isinstance(value, str):
        parts = [p.strip() for p in value.split(separator)]
        return [p for p in parts if p and p not in MISSING_VALUES]
    
    return []


# =============================================================================
# Standard Column Addition
# =============================================================================


def add_standard_columns(
    record: Dict[str, Any],
    archive: str,
    endpoint: str,
    snapshot_at: Union[str, datetime] = None,
) -> Dict[str, Any]:
    """
    Add standard tracking columns to a record.
    
    Args:
        record: Input record dict
        archive: Archive name
        endpoint: Endpoint name
        snapshot_at: Snapshot timestamp (defaults to now)
        
    Returns:
        Record with added standard columns
    """
    if snapshot_at is None:
        snapshot_at = datetime.utcnow()
    elif isinstance(snapshot_at, str):
        snapshot_at = datetime.fromisoformat(snapshot_at.replace("Z", "+00:00"))
    
    record["archive"] = archive
    record["snapshot_at"] = snapshot_at.isoformat()
    record["source_endpoint"] = endpoint
    
    return record


# =============================================================================
# Package Normalization
# =============================================================================


def normalize_package(
    package: Dict[str, Any],
    archive: str,
    snapshot_at: Union[str, datetime] = None
) -> Dict[str, Any]:
    """
    Normalize a package record from the API.
    
    Expected fields from API:
    - packageTitle
    - packageVersion
    - isLatest
    - lastModified
    - description
    - poseidonVersion
    - nrIndividuals
    
    Args:
        package: Raw package record
        archive: Archive name
        snapshot_at: Snapshot timestamp
        
    Returns:
        Normalized package record
    """
    normalized = add_standard_columns({}, archive, "packages", snapshot_at)
    
    # Core identifiers
    normalized["package_name"] = coerce_string(package.get("packageTitle"))
    normalized["package_version"] = coerce_string(package.get("packageVersion"))
    normalized["is_latest"] = package.get("isLatest", False)
    
    # Metadata
    normalized["last_modified"] = coerce_string(package.get("lastModified"))
    normalized["description"] = coerce_string(package.get("description"))
    normalized["poseidon_version"] = coerce_string(package.get("poseidonVersion"))
    normalized["nr_individuals"] = coerce_int(package.get("nrIndividuals"))
    
    # Keep raw JSON for forward compatibility
    normalized["raw_json"] = json.dumps(package)
    
    return normalized


# =============================================================================
# Individual Normalization
# =============================================================================


def normalize_individual(
    individual: Dict[str, Any],
    archive: str,
    snapshot_at: Union[str, datetime] = None
) -> Dict[str, Any]:
    """
    Normalize an individual record from the API.
    
    Core fields from API:
    - poseidonID (Poseidon_ID in janno)
    - groupNames (list)
    - packageTitle
    - packageVersion
    - isLatest
    - additionalJannoColumns (list of dicts)
    
    Args:
        individual: Raw individual record
        archive: Archive name
        snapshot_at: Snapshot timestamp
        
    Returns:
        Normalized individual record
    """
    normalized = add_standard_columns({}, archive, "individuals", snapshot_at)
    
    # Core identifiers (mandatory in Poseidon standard)
    normalized["poseidon_id"] = coerce_string(individual.get("poseidonID"))
    
    # Group names (list field)
    group_names = individual.get("groupNames", [])
    normalized["group_names"] = group_names if isinstance(group_names, list) else parse_list_field(group_names)
    normalized["primary_group_name"] = normalized["group_names"][0] if normalized["group_names"] else None
    
    # Package info
    normalized["package_name"] = coerce_string(individual.get("packageTitle"))
    normalized["package_version"] = coerce_string(individual.get("packageVersion"))
    normalized["is_latest"] = individual.get("isLatest", False)
    
    # Additional janno columns
    additional_cols = individual.get("additionalJannoColumns", [])
    
    # Flatten additional columns into the record
    for col_data in additional_cols:
        if isinstance(col_data, dict):
            col_name = col_data.get("additionalJannoColumn")
            col_value = col_data.get("additionalJannoColumnValue")
            
            if col_name:
                # Convert column name to snake_case for consistency
                normalized_col_name = col_name.lower().replace(" ", "_")
                normalized[normalized_col_name] = normalize_missing(col_value)
    
    # Ensure core mandatory fields are present
    if "genetic_sex" not in normalized:
        normalized["genetic_sex"] = None
    
    # Keep raw JSON
    normalized["raw_json"] = json.dumps(individual)
    
    return normalized


# =============================================================================
# Group Normalization
# =============================================================================


def normalize_group(
    group: Dict[str, Any],
    archive: str,
    snapshot_at: Union[str, datetime] = None
) -> Dict[str, Any]:
    """
    Normalize a group record from the API.
    
    Expected fields:
    - groupName
    - packageTitle
    - packageVersion
    - isLatest
    - nrIndividuals
    
    Args:
        group: Raw group record
        archive: Archive name
        snapshot_at: Snapshot timestamp
        
    Returns:
        Normalized group record
    """
    normalized = add_standard_columns({}, archive, "groups", snapshot_at)
    
    # Core identifier
    normalized["group_name"] = coerce_string(group.get("groupName"))
    
    # Package info
    normalized["package_name"] = coerce_string(group.get("packageTitle"))
    normalized["package_version"] = coerce_string(group.get("packageVersion"))
    normalized["is_latest"] = group.get("isLatest", False)
    
    # Metadata
    normalized["nr_individuals"] = coerce_int(group.get("nrIndividuals"))
    
    # Keep raw JSON
    normalized["raw_json"] = json.dumps(group)
    
    return normalized


# =============================================================================
# Batch Normalization
# =============================================================================


def normalize_packages_batch(
    packages: List[Dict[str, Any]],
    archive: str,
    snapshot_at: Union[str, datetime] = None
) -> List[Dict[str, Any]]:
    """Normalize a batch of package records."""
    return [normalize_package(p, archive, snapshot_at) for p in packages]


def normalize_individuals_batch(
    individuals: List[Dict[str, Any]],
    archive: str,
    snapshot_at: Union[str, datetime] = None
) -> List[Dict[str, Any]]:
    """Normalize a batch of individual records."""
    return [normalize_individual(i, archive, snapshot_at) for i in individuals]


def normalize_groups_batch(
    groups: List[Dict[str, Any]],
    archive: str,
    snapshot_at: Union[str, datetime] = None
) -> List[Dict[str, Any]]:
    """Normalize a batch of group records."""
    return [normalize_group(g, archive, snapshot_at) for g in groups]
