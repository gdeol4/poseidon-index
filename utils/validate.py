"""
Data validation checks for Poseidon metadata.

Hard checks for:
- Required identifiers (Poseidon_ID, Group_Name, Genetic_Sex)
- Duplicate detection
- Missing core fields
- Data quality issues
"""

import logging
from typing import Dict, Any, List, Tuple, Set
from collections import Counter

logger = logging.getLogger(__name__)

# =============================================================================
# Core Field Validation
# =============================================================================

# Mandatory fields according to Poseidon standard
MANDATORY_INDIVIDUAL_FIELDS = [
    "poseidon_id",
    "group_names",  # at least one group name required
    "genetic_sex",  # can be U (unknown), but must be present
]

MANDATORY_PACKAGE_FIELDS = [
    "package_name",
    "package_version",
]

MANDATORY_GROUP_FIELDS = [
    "group_name",
]

# Valid genetic sex values (per EIGENSTRAT/PLINK format restrictions)
VALID_GENETIC_SEX = ["F", "M", "U"]


def validate_individual_core_fields(individual: Dict[str, Any]) -> List[str]:
    """
    Validate that an individual record has all required core fields.
    
    Args:
        individual: Normalized individual record
        
    Returns:
        List of validation error messages (empty if valid)
    """
    errors = []
    
    # Check mandatory fields presence
    for field in MANDATORY_INDIVIDUAL_FIELDS:
        value = individual.get(field)
        
        if value is None or value == "":
            errors.append(f"Missing required field: {field}")
        
        # Special check for group_names (must be non-empty list)
        if field == "group_names" and (
            not isinstance(value, list) or len(value) == 0
        ):
            errors.append(f"group_names must be a non-empty list")
    
    # Validate genetic_sex values
    genetic_sex = individual.get("genetic_sex")
    if genetic_sex and genetic_sex not in VALID_GENETIC_SEX:
        errors.append(
            f"Invalid genetic_sex '{genetic_sex}'. Must be one of: {VALID_GENETIC_SEX}"
        )
    
    # Validate Poseidon_ID is not empty string
    poseidon_id = individual.get("poseidon_id")
    if poseidon_id is not None and isinstance(poseidon_id, str) and not poseidon_id.strip():
        errors.append("poseidon_id cannot be empty string")
    
    return errors


def validate_package_core_fields(package: Dict[str, Any]) -> List[str]:
    """Validate package core fields."""
    errors = []
    
    for field in MANDATORY_PACKAGE_FIELDS:
        value = package.get(field)
        if value is None or value == "":
            errors.append(f"Missing required field: {field}")
    
    return errors


def validate_group_core_fields(group: Dict[str, Any]) -> List[str]:
    """Validate group core fields."""
    errors = []
    
    for field in MANDATORY_GROUP_FIELDS:
        value = group.get(field)
        if value is None or value == "":
            errors.append(f"Missing required field: {field}")
    
    return errors


# =============================================================================
# Duplicate Detection
# =============================================================================


def find_duplicate_individuals(
    individuals: List[Dict[str, Any]]
) -> Dict[str, List[int]]:
    """
    Find duplicate Poseidon_IDs within the same archive.
    
    According to Poseidon spec, Poseidon_IDs must be unique within a package,
    but can appear across packages/versions.
    
    Args:
        individuals: List of normalized individual records
        
    Returns:
        Dict mapping duplicate Poseidon_ID to list of record indices
    """
    duplicates = {}
    
    # Group by (archive, package_name, package_version, poseidon_id)
    key_to_indices = {}
    
    for idx, ind in enumerate(individuals):
        key = (
            ind.get("archive"),
            ind.get("package_name"),
            ind.get("package_version"),
            ind.get("poseidon_id"),
        )
        
        if key not in key_to_indices:
            key_to_indices[key] = []
        key_to_indices[key].append(idx)
    
    # Find keys with multiple indices
    for key, indices in key_to_indices.items():
        if len(indices) > 1:
            archive, pkg, ver, pid = key
            dup_key = f"{archive}/{pkg}-{ver}/{pid}"
            duplicates[dup_key] = indices
    
    return duplicates


def find_duplicate_packages(
    packages: List[Dict[str, Any]]
) -> Dict[str, List[int]]:
    """
    Find duplicate packages (same archive, name, version).
    
    Args:
        packages: List of normalized package records
        
    Returns:
        Dict mapping duplicate key to list of record indices
    """
    duplicates = {}
    key_to_indices = {}
    
    for idx, pkg in enumerate(packages):
        key = (
            pkg.get("archive"),
            pkg.get("package_name"),
            pkg.get("package_version"),
        )
        
        if key not in key_to_indices:
            key_to_indices[key] = []
        key_to_indices[key].append(idx)
    
    for key, indices in key_to_indices.items():
        if len(indices) > 1:
            archive, name, ver = key
            dup_key = f"{archive}/{name}-{ver}"
            duplicates[dup_key] = indices
    
    return duplicates


# =============================================================================
# Batch Validation
# =============================================================================


def validate_individuals_batch(
    individuals: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Validate a batch of individual records.
    
    Returns:
        Dict with:
            - total: Total records
            - valid: Count of valid records
            - invalid: Count of invalid records
            - errors: List of (index, errors) tuples
            - duplicates: Dict of duplicate keys
    """
    results = {
        "total": len(individuals),
        "valid": 0,
        "invalid": 0,
        "errors": [],
        "duplicates": {},
    }
    
    for idx, ind in enumerate(individuals):
        errors = validate_individual_core_fields(ind)
        if errors:
            results["invalid"] += 1
            results["errors"].append((idx, errors))
        else:
            results["valid"] += 1
    
    results["duplicates"] = find_duplicate_individuals(individuals)
    
    return results


def validate_packages_batch(
    packages: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Validate a batch of package records."""
    results = {
        "total": len(packages),
        "valid": 0,
        "invalid": 0,
        "errors": [],
        "duplicates": {},
    }
    
    for idx, pkg in enumerate(packages):
        errors = validate_package_core_fields(pkg)
        if errors:
            results["invalid"] += 1
            results["errors"].append((idx, errors))
        else:
            results["valid"] += 1
    
    results["duplicates"] = find_duplicate_packages(packages)
    
    return results


def validate_groups_batch(
    groups: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Validate a batch of group records."""
    results = {
        "total": len(groups),
        "valid": 0,
        "invalid": 0,
        "errors": [],
    }
    
    for idx, grp in enumerate(groups):
        errors = validate_group_core_fields(grp)
        if errors:
            results["invalid"] += 1
            results["errors"].append((idx, errors))
        else:
            results["valid"] += 1
    
    return results


# =============================================================================
# Missing Field Analysis
# =============================================================================


def analyze_missing_fields(
    records: List[Dict[str, Any]],
    fields_to_check: List[str]
) -> Dict[str, int]:
    """
    Count missing values for specified fields across records.
    
    Args:
        records: List of records
        fields_to_check: Field names to analyze
        
    Returns:
        Dict mapping field name to count of missing values
    """
    missing_counts = {field: 0 for field in fields_to_check}
    
    for record in records:
        for field in fields_to_check:
            value = record.get(field)
            if value is None or value == "" or (isinstance(value, list) and len(value) == 0):
                missing_counts[field] += 1
    
    return missing_counts


# =============================================================================
# Validation Reports
# =============================================================================


def generate_validation_report(
    individuals: List[Dict[str, Any]] = None,
    packages: List[Dict[str, Any]] = None,
    groups: List[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Generate a comprehensive validation report for all data types.
    
    Args:
        individuals: List of normalized individual records (optional)
        packages: List of normalized package records (optional)
        groups: List of normalized group records (optional)
        
    Returns:
        Comprehensive validation report
    """
    report = {
        "timestamp": None,
        "individuals": None,
        "packages": None,
        "groups": None,
        "summary": {
            "total_records": 0,
            "total_errors": 0,
            "has_duplicates": False,
        }
    }
    
    from datetime import datetime
    report["timestamp"] = datetime.utcnow().isoformat()
    
    if individuals is not None:
        ind_validation = validate_individuals_batch(individuals)
        report["individuals"] = ind_validation
        report["summary"]["total_records"] += ind_validation["total"]
        report["summary"]["total_errors"] += ind_validation["invalid"]
        if ind_validation["duplicates"]:
            report["summary"]["has_duplicates"] = True
    
    if packages is not None:
        pkg_validation = validate_packages_batch(packages)
        report["packages"] = pkg_validation
        report["summary"]["total_records"] += pkg_validation["total"]
        report["summary"]["total_errors"] += pkg_validation["invalid"]
        if pkg_validation["duplicates"]:
            report["summary"]["has_duplicates"] = True
    
    if groups is not None:
        grp_validation = validate_groups_batch(groups)
        report["groups"] = grp_validation
        report["summary"]["total_records"] += grp_validation["total"]
        report["summary"]["total_errors"] += grp_validation["invalid"]
    
    return report


def print_validation_report(report: Dict[str, Any]) -> None:
    """Print a human-readable validation report."""
    print("\n" + "=" * 70)
    print("POSEIDON DATA VALIDATION REPORT")
    print("=" * 70)
    print(f"Generated: {report['timestamp']}")
    print()
    
    summary = report["summary"]
    print(f"Total Records: {summary['total_records']}")
    print(f"Total Errors: {summary['total_errors']}")
    print(f"Has Duplicates: {summary['has_duplicates']}")
    print()
    
    # Individuals
    if report["individuals"]:
        ind = report["individuals"]
        print("-" * 70)
        print("INDIVIDUALS")
        print(f"  Total: {ind['total']}")
        print(f"  Valid: {ind['valid']}")
        print(f"  Invalid: {ind['invalid']}")
        if ind["errors"]:
            print(f"  First 5 errors:")
            for idx, errors in ind["errors"][:5]:
                print(f"    Record {idx}: {', '.join(errors)}")
        if ind["duplicates"]:
            print(f"  Duplicates found: {len(ind['duplicates'])} keys")
            for key in list(ind["duplicates"].keys())[:5]:
                print(f"    {key}")
    
    # Packages
    if report["packages"]:
        pkg = report["packages"]
        print("-" * 70)
        print("PACKAGES")
        print(f"  Total: {pkg['total']}")
        print(f"  Valid: {pkg['valid']}")
        print(f"  Invalid: {pkg['invalid']}")
        if pkg["errors"]:
            print(f"  First 5 errors:")
            for idx, errors in pkg["errors"][:5]:
                print(f"    Record {idx}: {', '.join(errors)}")
        if pkg["duplicates"]:
            print(f"  Duplicates found: {len(pkg['duplicates'])} keys")
    
    # Groups
    if report["groups"]:
        grp = report["groups"]
        print("-" * 70)
        print("GROUPS")
        print(f"  Total: {grp['total']}")
        print(f"  Valid: {grp['valid']}")
        print(f"  Invalid: {grp['invalid']}")
        if grp["errors"]:
            print(f"  First 5 errors:")
            for idx, errors in grp["errors"][:5]:
                print(f"    Record {idx}: {', '.join(errors)}")
    
    print("=" * 70)
