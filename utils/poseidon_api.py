"""
HTTP client wrappers for Poseidon server API.

Provides functions to fetch packages, individuals, and groups metadata
from the Poseidon public archives.
"""

import time
import logging
from typing import Optional, Dict, Any, List

import requests

from . import config

logger = logging.getLogger(__name__)

# =============================================================================
# HTTP Session Setup
# =============================================================================


def get_session() -> requests.Session:
    """
    Create and configure a requests session with retry logic.
    
    Returns:
        Configured requests.Session object
    """
    session = requests.Session()
    session.headers.update({
        "User-Agent": config.USER_AGENT,
        "Accept": "application/json",
    })
    return session


# =============================================================================
# API Response Parsing
# =============================================================================


def parse_api_response(response_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parse the standard Poseidon API response format.
    
    The API returns:
    {
        "serverMessage": [...],
        "serverResponse": {
            "constructor": "...",
            "packageInfo" | "groupInfo" | "extIndInfo" | "bibInfo": [...]
        }
    }
    
    Args:
        response_data: Raw JSON response from API
        
    Returns:
        Parsed response with extracted data list
    """
    result = {
        "server_message": response_data.get("serverMessage", []),
        "constructor": None,
        "data": [],
    }
    
    server_response = response_data.get("serverResponse", {})
    result["constructor"] = server_response.get("constructor")
    
    # Extract the data based on which key is present
    for key in ["packageInfo", "groupInfo", "extIndInfo", "bibInfo"]:
        if key in server_response:
            result["data"] = server_response[key]
            result["data_key"] = key
            break
    
    return result


# =============================================================================
# Core API Functions
# =============================================================================


def fetch_with_retry(
    url: str,
    session: Optional[requests.Session] = None,
    max_retries: int = None,
    timeout: int = None
) -> Dict[str, Any]:
    """
    Fetch URL with retry logic.
    
    Args:
        url: URL to fetch
        session: Optional requests session (creates new if not provided)
        max_retries: Maximum retry attempts (default from config)
        timeout: Request timeout in seconds (default from config)
        
    Returns:
        JSON response data
        
    Raises:
        requests.RequestException: If all retries fail
    """
    if session is None:
        session = get_session()
    
    if max_retries is None:
        max_retries = config.MAX_RETRIES
    
    if timeout is None:
        timeout = config.REQUEST_TIMEOUT
    
    last_error = None
    
    for attempt in range(max_retries):
        try:
            logger.info(f"Fetching {url} (attempt {attempt + 1}/{max_retries})")
            response = session.get(url, timeout=timeout)
            response.raise_for_status()
            return response.json()
            
        except requests.RequestException as e:
            last_error = e
            logger.warning(f"Request failed (attempt {attempt + 1}): {e}")
            
            if attempt < max_retries - 1:
                delay = config.RETRY_DELAY * (attempt + 1)
                logger.info(f"Retrying in {delay} seconds...")
                time.sleep(delay)
    
    raise last_error


def fetch_packages(archive: str = None) -> Dict[str, Any]:
    """
    Fetch packages list from Poseidon server.
    
    Args:
        archive: Archive name (default: community-archive)
        
    Returns:
        Dict with:
            - server_message: List of server messages
            - data: List of package info dicts
            - archive: Archive name
            - raw_response: Original JSON response
    """
    url = config.get_endpoint_url("packages", archive)
    archive = archive or config.DEFAULT_ARCHIVE
    
    logger.info(f"Fetching packages from {archive}")
    raw_response = fetch_with_retry(url)
    parsed = parse_api_response(raw_response)
    
    return {
        "server_message": parsed["server_message"],
        "data": parsed["data"],
        "archive": archive,
        "raw_response": raw_response,
    }


def fetch_individuals(
    archive: str = None,
    additional_columns: str = None
) -> Dict[str, Any]:
    """
    Fetch individuals (janno) list from Poseidon server.
    
    Args:
        archive: Archive name (default: community-archive)
        additional_columns: Additional janno columns to fetch ("ALL" for all)
        
    Returns:
        Dict with:
            - server_message: List of server messages
            - data: List of individual info dicts
            - archive: Archive name
            - raw_response: Original JSON response
    """
    if additional_columns is None:
        additional_columns = config.ADDITIONAL_JANNO_COLUMNS
    
    url = config.get_individuals_url(archive, additional_columns)
    archive = archive or config.DEFAULT_ARCHIVE
    
    logger.info(f"Fetching individuals from {archive}")
    raw_response = fetch_with_retry(url)
    parsed = parse_api_response(raw_response)
    
    return {
        "server_message": parsed["server_message"],
        "data": parsed["data"],
        "archive": archive,
        "raw_response": raw_response,
    }


def fetch_groups(archive: str = None) -> Dict[str, Any]:
    """
    Fetch groups list from Poseidon server.
    
    Args:
        archive: Archive name (default: community-archive)
        
    Returns:
        Dict with:
            - server_message: List of server messages
            - data: List of group info dicts
            - archive: Archive name
            - raw_response: Original JSON response
    """
    url = config.get_endpoint_url("groups", archive)
    archive = archive or config.DEFAULT_ARCHIVE
    
    logger.info(f"Fetching groups from {archive}")
    raw_response = fetch_with_retry(url)
    parsed = parse_api_response(raw_response)
    
    return {
        "server_message": parsed["server_message"],
        "data": parsed["data"],
        "archive": archive,
        "raw_response": raw_response,
    }


def fetch_bibliography(archive: str = None) -> Dict[str, Any]:
    """
    Fetch bibliography list from Poseidon server.
    
    Args:
        archive: Archive name (default: community-archive)
        
    Returns:
        Dict with:
            - server_message: List of server messages
            - data: List of bibliography info dicts
            - archive: Archive name
            - raw_response: Original JSON response
    """
    url = config.get_endpoint_url("bibliography", archive)
    archive = archive or config.DEFAULT_ARCHIVE
    
    logger.info(f"Fetching bibliography from {archive}")
    raw_response = fetch_with_retry(url)
    parsed = parse_api_response(raw_response)
    
    return {
        "server_message": parsed["server_message"],
        "data": parsed["data"],
        "archive": archive,
        "raw_response": raw_response,
    }


# =============================================================================
# Convenience Functions
# =============================================================================


def fetch_all_archives_packages() -> Dict[str, Dict[str, Any]]:
    """
    Fetch packages from all configured archives.
    
    Returns:
        Dict mapping archive name to packages response
    """
    results = {}
    for archive in config.ARCHIVES:
        try:
            results[archive] = fetch_packages(archive)
        except requests.RequestException as e:
            logger.error(f"Failed to fetch packages from {archive}: {e}")
            results[archive] = {"error": str(e), "archive": archive, "data": []}
    return results


def fetch_all_archives_individuals() -> Dict[str, Dict[str, Any]]:
    """
    Fetch individuals from all configured archives.
    
    Returns:
        Dict mapping archive name to individuals response
    """
    results = {}
    for archive in config.ARCHIVES:
        try:
            results[archive] = fetch_individuals(archive)
        except requests.RequestException as e:
            logger.error(f"Failed to fetch individuals from {archive}: {e}")
            results[archive] = {"error": str(e), "archive": archive, "data": []}
    return results


def fetch_all_archives_groups() -> Dict[str, Dict[str, Any]]:
    """
    Fetch groups from all configured archives.
    
    Returns:
        Dict mapping archive name to groups response
    """
    results = {}
    for archive in config.ARCHIVES:
        try:
            results[archive] = fetch_groups(archive)
        except requests.RequestException as e:
            logger.error(f"Failed to fetch groups from {archive}: {e}")
            results[archive] = {"error": str(e), "archive": archive, "data": []}
    return results


def get_archive_summary(archive: str = None) -> Dict[str, Any]:
    """
    Get a quick summary of an archive (package/individual/group counts).
    
    Args:
        archive: Archive name (default: community-archive)
        
    Returns:
        Dict with counts and basic info
    """
    archive = archive or config.DEFAULT_ARCHIVE
    
    summary = {
        "archive": archive,
        "packages_count": 0,
        "individuals_count": 0,
        "groups_count": 0,
        "errors": [],
    }
    
    try:
        packages = fetch_packages(archive)
        summary["packages_count"] = len(packages["data"])
    except requests.RequestException as e:
        summary["errors"].append(f"packages: {e}")
    
    try:
        individuals = fetch_individuals(archive, additional_columns=None)
        summary["individuals_count"] = len(individuals["data"])
    except requests.RequestException as e:
        summary["errors"].append(f"individuals: {e}")
    
    try:
        groups = fetch_groups(archive)
        summary["groups_count"] = len(groups["data"])
    except requests.RequestException as e:
        summary["errors"].append(f"groups: {e}")
    
    return summary
