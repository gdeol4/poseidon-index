#!/usr/bin/env python
"""
Quick test script to verify the Poseidon Index installation.

Tests:
- Module imports
- Configuration
- API connectivity
- Warehouse setup
"""

import sys
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


def test_imports():
    """Test that all modules can be imported."""
    logger.info("Testing module imports...")
    
    try:
        from utils import config, poseidon_api, snapshots, normalize
        from utils import warehouse, validate, export, jobs
        import sync
        import app
        logger.info("✓ All modules imported successfully")
        return True
    except ImportError as e:
        logger.error(f"✗ Import error: {e}")
        return False


def test_config():
    """Test configuration setup."""
    logger.info("Testing configuration...")
    
    try:
        from utils import config
        
        assert config.POSEIDON_SERVER_URL, "Server URL not configured"
        assert config.ARCHIVES, "No archives configured"
        assert config.DATA_DIR.exists(), "Data directory not created"
        
        logger.info(f"  Server: {config.POSEIDON_SERVER_URL}")
        logger.info(f"  Archives: {', '.join(config.ARCHIVES)}")
        logger.info(f"  Data dir: {config.DATA_DIR}")
        logger.info("✓ Configuration OK")
        return True
    except Exception as e:
        logger.error(f"✗ Configuration error: {e}")
        return False


def test_api_connectivity():
    """Test connection to Poseidon server."""
    logger.info("Testing API connectivity...")
    
    try:
        from utils import poseidon_api
        
        # Try to get a summary for default archive
        summary = poseidon_api.get_archive_summary()
        
        logger.info(f"  Archive: {summary['archive']}")
        logger.info(f"  Packages: {summary['packages_count']}")
        logger.info(f"  Individuals: {summary['individuals_count']}")
        logger.info(f"  Groups: {summary['groups_count']}")
        
        if summary['errors']:
            logger.warning(f"  Errors: {summary['errors']}")
        
        logger.info("✓ API connectivity OK")
        return True
    except Exception as e:
        logger.error(f"✗ API connectivity error: {e}")
        return False


def test_warehouse():
    """Test warehouse initialization."""
    logger.info("Testing warehouse setup...")
    
    try:
        from utils import warehouse
        
        # Create tables
        warehouse.create_tables()
        
        # Check if warehouse file exists
        from utils import config
        assert config.WAREHOUSE_PATH.exists(), "Warehouse file not created"
        
        logger.info(f"  Warehouse: {config.WAREHOUSE_PATH}")
        logger.info("✓ Warehouse setup OK")
        return True
    except Exception as e:
        logger.error(f"✗ Warehouse error: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 70)
    print("POSEIDON INDEX - INSTALLATION TEST")
    print("=" * 70)
    print()
    
    tests = [
        ("Module Imports", test_imports),
        ("Configuration", test_config),
        ("API Connectivity", test_api_connectivity),
        ("Warehouse Setup", test_warehouse),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            logger.error(f"Test '{name}' crashed: {e}")
            results.append((name, False))
        print()
    
    # Summary
    print("=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for name, success in results:
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"{status:10} {name}")
    
    print()
    print(f"Result: {passed}/{total} tests passed")
    print("=" * 70)
    
    if passed == total:
        print()
        print("🎉 All tests passed! You're ready to run the application.")
        print()
        print("Next steps:")
        print("  1. Start the Flask app: python app.py")
        print("  2. Open browser: http://localhost:5000")
        print("  3. Run your first sync from the dashboard")
        return 0
    else:
        print()
        print("⚠️  Some tests failed. Please check the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
