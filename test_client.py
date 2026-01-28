#!/usr/bin/env python3
"""
Test client for Voltage SecureData MCP HTTP Server
Validates that the MCP server works correctly via HTTP REST API
"""

import asyncio
import json
import sys
from typing import Optional, Dict, Any
import httpx
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def test_list_tools(server_url: str) -> bool:
    """
    Test listing available tools
    
    Args:
        server_url: Base URL of the MCP server
        
    Returns:
        True if successful, False otherwise
    """
    logger.info("Testing /tools endpoint...")
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{server_url}/tools")
            response.raise_for_status()
            tools = response.json()
            
            logger.info(f"✓ Found {len(tools)} tool(s):")
            for tool in tools:
                logger.info(f"  - {tool['name']}: {tool['description']}")
            return True
    except Exception as e:
        logger.error(f"✗ Error listing tools: {str(e)}")
        return False


async def test_list_formats(server_url: str) -> bool:
    """
    Test the list encryption formats endpoint
    
    Args:
        server_url: Base URL of the MCP server
        
    Returns:
        True if successful, False otherwise
    """
    logger.info("Testing /formats endpoint (list_encryption_formats tool)...")
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(f"{server_url}/formats")
            response.raise_for_status()
            result = response.json()
            
            if result.get("success"):
                formats = result.get("formats", [])
                count = result.get("count", len(formats))
                policy_url = result.get("policy_url", "")
                
                logger.info(f"✓ Successfully retrieved {count} encryption format(s)")
                logger.info(f"  Policy URL: {policy_url}")
                
                if formats:
                    logger.info("\n  Available formats:")
                    for i, fmt in enumerate(formats[:20], 1):  # Show first 20 formats
                        fmt_name = fmt.get("name", "Unknown")
                        fmt_type = fmt.get("type", "Unknown")
                        fmt_desc = fmt.get("description", "")
                        logger.info(f"    {i}. {fmt_name} ({fmt_type})")
                        if fmt_desc:
                            logger.info(f"       {fmt_desc}")
                    
                    if len(formats) > 20:
                        logger.info(f"    ... and {len(formats) - 20} more format(s)")
                    
                    # Show format statistics
                    type_counts = {}
                    for fmt in formats:
                        fmt_type = fmt.get("type", "Unknown")
                        type_counts[fmt_type] = type_counts.get(fmt_type, 0) + 1
                    
                    logger.info("\n  Format type distribution:")
                    for fmt_type, count in sorted(type_counts.items()):
                        logger.info(f"    - {fmt_type}: {count}")
                else:
                    logger.warning("  ⚠ No formats found in policy file")
                
                return True
            else:
                error = result.get("error", "Unknown error")
                logger.error(f"✗ Failed to retrieve formats: {error}")
                return False
                
    except httpx.HTTPStatusError as e:
        logger.error(f"✗ HTTP error: {e.response.status_code} - {e.response.text}")
        return False
    except Exception as e:
        logger.error(f"✗ Error listing formats: {str(e)}")
        return False


async def test_encrypt_endpoint(server_url: str) -> bool:
    """
    Test the encrypt endpoint with various test cases
    
    Args:
        server_url: Base URL of the MCP server
        
    Returns:
        True if all tests pass, False otherwise
    """
    # Test cases
    test_cases = [
        {
            "name": "Test 1: SSN Protection",
            "data": "012-34-5678",
            "format": "SSN",
            "field_name": "ssn_field"
        },
        {
            "name": "Test 2: Email format",
            "data": "test@example.com",
            "format": "AUTO",
            "field_name": "email_field"
        }
    ]
    
    success_count = 0
    fail_count = 0
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        for test_case in test_cases:
            logger.info(f"\n{'='*60}")
            logger.info(f"{test_case['name']}")
            logger.info(f"{'='*60}")
            logger.info(f"Original data: {test_case['data']}")
            logger.info(f"Format: {test_case['format']}")
            
            try:
                # Call the encrypt endpoint
                payload = {
                    "data_to_be_encrypted": test_case["data"],
                    "encryption_format": test_case["format"],
                    "field_name": test_case.get("field_name", "data")
                }
                
                response = await client.post(
                    f"{server_url}/encrypt",
                    json=payload
                )
                response.raise_for_status()
                result = response.json()
                
                if result.get("success"):
                    logger.info(f"✓ Encryption successful!")
                    logger.info(f"  Encrypted data: {result.get('encrypted_data')}")
                    logger.info(f"  Voltage format: {result.get('voltage_format')}")
                    logger.info(f"  Original length: {result.get('original_length')}")
                    logger.info(f"  Encrypted length: {result.get('encrypted_length')}")
                    success_count += 1
                else:
                    logger.error(f"✗ Encryption failed: {result.get('error')}")
                    fail_count += 1
                    
            except httpx.HTTPStatusError as e:
                logger.error(f"✗ HTTP error: {e.response.status_code} - {e.response.text}")
                fail_count += 1
            except Exception as e:
                logger.error(f"✗ Error: {str(e)}")
                fail_count += 1
    
    # Summary
    logger.info(f"\n{'='*60}")
    logger.info("Test Summary")
    logger.info(f"{'='*60}")
    logger.info(f"Total tests: {len(test_cases)}")
    logger.info(f"Successful: {success_count}")
    logger.info(f"Failed: {fail_count}")
    
    return fail_count == 0


async def test_health_check(server_url: str = "http://localhost:8000"):
    """
    Test the health check endpoint
    
    Args:
        server_url: Base URL of the MCP server
    """
    logger.info(f"Testing health check endpoint at {server_url}/health")
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{server_url}/health", timeout=5.0)
            data = response.json()
            
            if response.status_code == 200:
                logger.info(f"✓ Health check passed: {data.get('message', 'Server is healthy')}")
                return True
            else:
                # Server is running but unhealthy (likely missing config)
                logger.warning(f"⚠ Health check returned {response.status_code}: {data.get('message', 'Unknown error')}")
                if "error" in data:
                    logger.warning(f"  Error details: {data['error']}")
                logger.warning("  This usually means environment variables are not set.")
                logger.warning("  Please set: VOLTAGE_SDA_HOST, VOLTAGE_IDENTITY, VOLTAGE_SHARE_SECRET")
                return False
    except httpx.ConnectError:
        logger.error(f"✗ Cannot connect to server at {server_url}")
        logger.error("  Make sure the server is running: python server_http.py")
        return False
    except Exception as e:
        logger.error(f"✗ Health check failed: {str(e)}")
        return False


async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Test Voltage SecureData MCP HTTP Server")
    parser.add_argument(
        "--url",
        type=str,
        default="http://localhost:8000",
        help="MCP server URL (default: http://localhost:8000)"
    )
    parser.add_argument(
        "--skip-health",
        action="store_true",
        help="Skip health check test"
    )
    parser.add_argument(
        "--skip-tools",
        action="store_true",
        help="Skip tools listing test"
    )
    parser.add_argument(
        "--skip-formats",
        action="store_true",
        help="Skip encryption formats listing test"
    )
    
    args = parser.parse_args()
    
    logger.info("="*60)
    logger.info("Voltage SecureData MCP HTTP Server Test Client")
    logger.info("="*60)
    
    all_tests_passed = True
    
    # Test health check first
    if not args.skip_health:
        health_ok = await test_health_check(args.url)
        if not health_ok:
            logger.error("Health check failed. Server may not be running.")
            sys.exit(1)
        logger.info("")
        all_tests_passed = all_tests_passed and health_ok
    
    # Test listing tools
    if not args.skip_tools:
        tools_ok = await test_list_tools(args.url)
        logger.info("")
        all_tests_passed = all_tests_passed and tools_ok
    
    # Test listing encryption formats
    if not args.skip_formats:
        formats_ok = await test_list_formats(args.url)
        logger.info("")
        all_tests_passed = all_tests_passed and formats_ok
    
    # Test encryption endpoint
    encrypt_ok = await test_encrypt_endpoint(args.url)
    all_tests_passed = all_tests_passed and encrypt_ok
    
    # Final summary
    logger.info(f"\n{'='*60}")
    logger.info("Final Result")
    logger.info(f"{'='*60}")
    if all_tests_passed:
        logger.info("✓ All tests passed!")
    else:
        logger.warning("⚠ Some tests failed")
    
    sys.exit(0 if all_tests_passed else 1)


if __name__ == "__main__":
    asyncio.run(main())
