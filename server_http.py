#!/usr/bin/env python3
"""
Voltage SecureData MCP HTTP Server
Provides encryption functionality through HTTP REST API
"""

import asyncio
import json
import os
import base64
from typing import Any, Optional, Dict, List
import httpx
import logging
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import uvicorn
from mcp.server import Server
from mcp.types import Tool, TextContent
import xml.etree.ElementTree as ET

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # python-dotenv not installed, skip .env loading
    pass

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import the Voltage client and server logic from server.py
# We'll duplicate the necessary classes here for HTTP server
class VoltageSecureDataClient:
    """Client for interacting with Voltage SecureData REST API"""
    
    def __init__(self, sda_host: str, identity: str, share_secret: str, verify_ssl: bool = False):
        """
        Initialize Voltage SecureData client
        
        Args:
            sda_host: Voltage SDA host (e.g., pocdemo.voltagedemo.com)
            identity: SecureData identity (typically email format)
            share_secret: Shared secret for authentication
            verify_ssl: Whether to verify SSL certificates (default: False)
        """
        self.sda_host = sda_host.rstrip('/')
        self.identity = identity
        self.share_secret = share_secret
        self.verify_ssl = verify_ssl
        # URL format: https://voltage-pp-0000.{SDA_Host}/vibesimple/rest/v1/protect-fields
        self.base_url = f"https://voltage-pp-0000.{self.sda_host}/vibesimple/rest/v1"
        # Policy URL for getting encryption formats
        self.policy_url = f"https://voltage-pp-0000.{self.sda_host}/policy/clientPolicy.xml"
        
    def _build_auth_header(self) -> str:
        """
        Build Voltage SecureData authentication header
        
        Returns:
            Authorization header string in VSAuth format
        """
        # Base64 encode the shared secret
        encoded_bytes = base64.b64encode(self.share_secret.encode("utf-8"))
        encoded_secret = str(encoded_bytes, "utf-8")
        
        # Build VSAuth header
        vsauth_data = f'vsauth_data="{encoded_secret}",'
        vsauth_identity_ascii = f'vsauth_identity_ascii="{self.identity}",'
        
        auth_header = (
            'VSAuth vsauth_method="sharedSecret",'
            + vsauth_data
            + vsauth_identity_ascii
            + 'vsauth_version="200"'
        )
        
        return auth_header
    
    def _map_format_to_voltage_format(self, encryption_format: str) -> str:
        """
        Return the format as-is without mapping
        The format will be passed directly to Voltage API
        
        Args:
            encryption_format: Format string provided by client
            
        Returns:
            Format string to use with Voltage API
        """
        # Simply return the format as provided by the client
        # No mapping or transformation is performed
        return encryption_format.strip()
    
    async def encrypt_data(self, data: str, encryption_format: str, field_name: str = "data") -> dict:
        """
        Encrypt data using Voltage SecureData REST API
        
        Args:
            data: Data to be encrypted
            encryption_format: Encryption format (e.g., 'ssn', 'cc', 'email', 'auto', etc.)
            field_name: Field name for the encrypted data (default: 'data')
            
        Returns:
            Dictionary containing encrypted data and metadata
        """
        try:
            # Use format as provided by client (no mapping)
            voltage_format = encryption_format.strip()
            logger.info(f"Encrypting data with format: '{voltage_format}'")
            
            # Prepare authentication header
            auth_header = self._build_auth_header()
            
            # Prepare headers
            headers = {
                'authorization': auth_header,
                'content-type': 'application/json',
            }
            
            # Prepare request payload in Voltage API format
            payload = {
                "fields": [
                    {
                        "fieldName": field_name,
                        "format": voltage_format,
                        "data": [data]
                    }
                ]
            }
            
            # Make REST API call to protect-fields endpoint
            async with httpx.AsyncClient(timeout=30.0, verify=self.verify_ssl) as client:
                response = await client.post(
                    f"{self.base_url}/protect-fields",
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                result = response.json()
                
                # Extract encrypted data from response
                # Response format: {"fields": [{"fieldName": "...", "data": ["encrypted_data"]}]}
                encrypted_data = None
                if "fields" in result and len(result["fields"]) > 0:
                    field = result["fields"][0]
                    if "data" in field and len(field["data"]) > 0:
                        encrypted_data = field["data"][0]
                
                if encrypted_data is None:
                    logger.warning("Unexpected response format from Voltage API")
                    encrypted_data = result.get("encrypted_data", "")
                
                logger.info(f"Successfully encrypted data with format: {encryption_format} ({voltage_format})")
                return {
                    "success": True,
                    "encrypted_data": encrypted_data,
                    "format": encryption_format,
                    "voltage_format": voltage_format,
                    "original_data": data,
                    "original_length": len(data),
                    "encrypted_length": len(encrypted_data) if encrypted_data else 0
                }
                
        except httpx.HTTPStatusError as e:
            error_text = e.response.text
            error_status = e.response.status_code
            
            # Try to parse error response for better error messages
            try:
                error_json = e.response.json()
                error_message = error_json.get("message", error_text)
                error_code = error_json.get("code", "")
                
                # Check if it's a format not found error
                if "PREDEFINED_FORMAT_NOT_FOUND" in error_message or "format" in error_message.lower():
                    logger.error(
                        f"Format '{voltage_format}' not found on Voltage SDA server. "
                        f"Error: {error_message} (Code: {error_code})"
                    )
                    logger.info(
                        f"Tip: The format '{voltage_format}' may not be configured on your Voltage SDA server. "
                        f"Please check your Voltage SDA configuration or try using a custom format name."
                    )
                
                return {
                    "success": False,
                    "error": error_message,
                    "error_code": error_code,
                    "error_type": "http_error",
                    "voltage_format_used": voltage_format,
                    "suggestion": "The format may not be configured on your Voltage SDA server. Check your SDA configuration or try a different format."
                }
            except (json.JSONDecodeError, AttributeError):
                # If response is not JSON, return raw text
                return {
                    "success": False,
                    "error": f"HTTP {error_status}: {error_text}",
                    "error_type": "http_error",
                    "voltage_format_used": voltage_format
                }
        except httpx.RequestError as e:
            logger.error(f"Request error during encryption: {str(e)}")
            return {
                "success": False,
                "error": f"Request failed: {str(e)}",
                "error_type": "request_error"
            }
        except Exception as e:
            logger.error(f"Unexpected error during encryption: {str(e)}")
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}",
                "error_type": "unknown_error"
            }
    
    async def list_encryption_formats(self) -> dict:
        """
        List all supported encryption formats from Voltage SDA policy file
        
        Returns:
            Dictionary containing list of encryption formats
        """
        try:
            # Prepare authentication header
            auth_header = self._build_auth_header()
            
            # Prepare headers
            headers = {
                'authorization': auth_header,
            }
            
            # Fetch policy XML file
            async with httpx.AsyncClient(timeout=30.0, verify=self.verify_ssl) as client:
                response = await client.get(
                    self.policy_url,
                    headers=headers
                )
                response.raise_for_status()
                xml_content = response.text
                
                # Parse XML to extract formats
                formats = self._parse_policy_xml(xml_content)
                
                logger.info(f"Successfully retrieved {len(formats)} encryption formats from policy file")
                return {
                    "success": True,
                    "formats": formats,
                    "count": len(formats),
                    "policy_url": self.policy_url
                }
                
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching policy: {e.response.status_code} - {e.response.text}")
            return {
                "success": False,
                "error": f"HTTP {e.response.status_code}: {e.response.text}",
                "error_type": "http_error"
            }
        except httpx.RequestError as e:
            logger.error(f"Request error fetching policy: {str(e)}")
            return {
                "success": False,
                "error": f"Request failed: {str(e)}",
                "error_type": "request_error"
            }
        except ET.ParseError as e:
            logger.error(f"XML parsing error: {str(e)}")
            return {
                "success": False,
                "error": f"Failed to parse policy XML: {str(e)}",
                "error_type": "parse_error"
            }
        except Exception as e:
            logger.error(f"Unexpected error fetching formats: {str(e)}")
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}",
                "error_type": "unknown_error"
            }
    
    def _parse_policy_xml(self, xml_content: str) -> List[Dict[str, Any]]:
        """
        Parse Voltage policy XML to extract encryption formats
        Based on actual clientPolicy.xml structure
        
        Args:
            xml_content: XML content from policy file
            
        Returns:
            List of format dictionaries with name and details
        """
        formats = []
        try:
            root = ET.fromstring(xml_content)
            
            # Pattern 1: TokenizationFormats section
            # <TokenizationFormats>
            #   <Format name="sst-demo" dataType="CC" protectionType="Stateless" />
            tokenization_formats = root.findall('.//TokenizationFormats/Format')
            for fmt_elem in tokenization_formats:
                format_name = fmt_elem.get('name')
                if format_name:
                    formats.append({
                        "name": format_name,
                        "type": "Tokenization",
                        "dataType": fmt_elem.get('dataType', ''),
                        "protectionType": fmt_elem.get('protectionType', ''),
                        "description": f"Tokenization format: {fmt_elem.get('dataType', 'Unknown')} type"
                    })
            
            # Pattern 2: encryptionSettingsVersionedV2 section
            # <encryptionSettingsVersionedV2>
            #   <FormatMappings>
            #     <FormatMapping formatNameVersioned="CC" ...>
            versioned_v2 = root.find('.//encryptionSettingsVersionedV2')
            if versioned_v2 is not None:
                format_mappings = versioned_v2.findall('.//FormatMapping')
                for mapping in format_mappings:
                    format_name = mapping.get('formatNameVersioned')
                    if format_name:
                        # Extract input type
                        input_type = mapping.get('inputType', '')
                        
                        # Extract algorithm from child elements
                        algorithm = 'Unknown'
                        for spec in mapping.findall('.//*FormatSpec'):
                            algorithm = spec.get('algorithm', algorithm)
                            if not algorithm:
                                algorithm = spec.get('algorithm', 'Unknown')
                        
                        # Extract protection type if present
                        protection_type = mapping.get('protectionType', '')
                        
                        # Extract value if present (for string/date formats)
                        value = mapping.get('value', '')
                        
                        # Determine format category
                        format_category = 'FPE'
                        if protection_type and 'Tokenization' in protection_type:
                            format_category = 'Tokenization'
                        elif input_type == 'CC':
                            format_category = 'Credit Card'
                        elif input_type == 'SSN':
                            format_category = 'SSN'
                        elif input_type == 'Date':
                            format_category = 'Date'
                        elif input_type == 'Number':
                            format_category = 'Number'
                        elif input_type == 'String':
                            format_category = 'String'
                        
                        description_parts = []
                        if input_type:
                            description_parts.append(f"Input type: {input_type}")
                        if algorithm and algorithm != 'Unknown':
                            description_parts.append(f"Algorithm: {algorithm}")
                        if value:
                            description_parts.append(f"Format: {value}")
                        if protection_type:
                            description_parts.append(f"Protection: {protection_type}")
                        
                        formats.append({
                            "name": format_name,
                            "type": format_category,
                            "inputType": input_type,
                            "algorithm": algorithm,
                            "protectionType": protection_type,
                            "value": value,
                            "description": "; ".join(description_parts) if description_parts else f"{format_category} format"
                        })
            
            # Pattern 3: encryptionSettingsVersioned section (older format)
            # <encryptionSettingsVersioned>
            #   <FormatMappings>
            #     <FormatMapping formatNameVersioned="fpe-alphanumeric" ...>
            versioned = root.find('.//encryptionSettingsVersioned')
            if versioned is not None:
                format_mappings = versioned.findall('.//FormatMapping')
                for mapping in format_mappings:
                    format_name = mapping.get('formatNameVersioned')
                    if format_name and format_name not in [f['name'] for f in formats]:
                        input_type = mapping.get('inputType', 'String')
                        value = mapping.get('value', '')
                        
                        # Extract algorithm
                        algorithm = 'Unknown'
                        for spec in mapping.findall('.//StringFormatSpec'):
                            algorithm = spec.get('algorithm', 'FFX')
                        
                        description_parts = []
                        if input_type:
                            description_parts.append(f"Input type: {input_type}")
                        if algorithm:
                            description_parts.append(f"Algorithm: {algorithm}")
                        if value:
                            description_parts.append(f"Value: {value}")
                        
                        formats.append({
                            "name": format_name,
                            "type": "FPE",
                            "inputType": input_type,
                            "algorithm": algorithm,
                            "value": value,
                            "description": "; ".join(description_parts) if description_parts else "FPE format"
                        })
            
            # Remove duplicates based on name (keep the first occurrence)
            seen = set()
            unique_formats = []
            for fmt in formats:
                if fmt['name'] not in seen:
                    seen.add(fmt['name'])
                    unique_formats.append(fmt)
            
            # Sort by name for consistent output
            unique_formats.sort(key=lambda x: x['name'])
            
            logger.info(f"Parsed {len(unique_formats)} unique encryption formats from policy XML")
            return unique_formats
            
        except ET.ParseError as e:
            logger.error(f"XML parsing error: {str(e)}")
            # If XML parsing fails, try to extract format names using regex as fallback
            import re
            formats_fallback = []
            
            # Look for formatNameVersioned attributes
            format_patterns = [
                r'formatNameVersioned=["\']([^"\']+)["\']',
                r'<Format[^>]*name=["\']([^"\']+)["\']',
            ]
            
            for pattern in format_patterns:
                matches = re.findall(pattern, xml_content, re.IGNORECASE)
                for match in matches:
                    if match not in [f['name'] for f in formats_fallback]:
                        formats_fallback.append({
                            "name": match,
                            "type": "extracted",
                            "description": "Extracted from XML (parsing failed)"
                        })
            
            return formats_fallback


class VoltageSecureDataMCPServer:
    """MCP Server for Voltage SecureData encryption"""
    
    def __init__(self):
        self.server = Server("voltage-securedata")
        self.voltage_client: Optional[VoltageSecureDataClient] = None
        self._setup_handlers()
        
    def _load_config(self):
        """Load configuration from environment variables"""
        sda_host = os.getenv("VOLTAGE_SDA_HOST")
        identity = os.getenv("VOLTAGE_IDENTITY")
        share_secret = os.getenv("VOLTAGE_SHARE_SECRET")
        verify_ssl = os.getenv("VOLTAGE_VERIFY_SSL", "false").lower() == "true"
        
        if not all([sda_host, identity, share_secret]):
            raise ValueError(
                "Missing required configuration. Please set:\n"
                "- VOLTAGE_SDA_HOST (e.g., pocdemo.voltagedemo.com)\n"
                "- VOLTAGE_IDENTITY (e.g., demo@voltage.com)\n"
                "- VOLTAGE_SHARE_SECRET (e.g., voltage123)"
            )
        
        return sda_host, identity, share_secret, verify_ssl
    
    def _setup_handlers(self):
        """Setup MCP protocol handlers"""
        
        @self.server.list_tools()
        async def list_tools() -> list[Tool]:
            """List available tools"""
            return [
                Tool(
                    name="encrypt_data",
                    description="Encrypt data using Voltage SecureData. Supports various encryption formats like SSN, credit card, email, etc.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "data_to_be_encrypted": {
                                "type": "string",
                                "description": "The data to be encrypted"
                            },
                            "encryption_format": {
                                "type": "string",
                                "description": "The encryption format. Can be user-friendly name (ssn, cc, email, auto, phone, date, numeric, alphanumeric) or Voltage format (e.g., PREDEFINED::UNICODE_BASE32K, PREDEFINED::SSN, etc.)"
                            },
                            "field_name": {
                                "type": "string",
                                "description": "Optional field name for the encrypted data (default: 'data')"
                            }
                        },
                        "required": ["data_to_be_encrypted", "encryption_format"]
                    }
                ),
                Tool(
                    name="list_encryption_formats",
                    description="List all supported encryption formats from the Voltage SDA policy file. Retrieves available formats from the clientPolicy.xml endpoint.",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                )
            ]
        
        @self.server.call_tool()
        async def call_tool(name: str, arguments: Any) -> list[TextContent]:
            """Handle tool calls"""
            if name == "encrypt_data":
                # Initialize client if not already done
                if self.voltage_client is None:
                    try:
                        sda_host, identity, share_secret, verify_ssl = self._load_config()
                        self.voltage_client = VoltageSecureDataClient(
                            sda_host, identity, share_secret, verify_ssl
                        )
                    except ValueError as e:
                        return [TextContent(
                            type="text",
                            text=json.dumps({
                                "success": False,
                                "error": str(e)
                            }, indent=2)
                        )]
                
                # Extract parameters
                data_to_encrypt = arguments.get("data_to_be_encrypted")
                encryption_format = arguments.get("encryption_format")
                field_name = arguments.get("field_name", "data")
                
                if not data_to_encrypt:
                    return [TextContent(
                        type="text",
                        text=json.dumps({
                            "success": False,
                            "error": "data_to_be_encrypted parameter is required"
                        }, indent=2)
                    )]
                
                if not encryption_format:
                    return [TextContent(
                        type="text",
                        text=json.dumps({
                            "success": False,
                            "error": "encryption_format parameter is required"
                        }, indent=2)
                    )]
                
                # Perform encryption
                result = await self.voltage_client.encrypt_data(
                    data_to_encrypt,
                    encryption_format,
                    field_name
                )
                
                return [TextContent(
                    type="text",
                    text=json.dumps(result, indent=2)
                )]
            elif name == "list_encryption_formats":
                # Initialize client if not already done
                if self.voltage_client is None:
                    try:
                        sda_host, identity, share_secret, verify_ssl = self._load_config()
                        self.voltage_client = VoltageSecureDataClient(
                            sda_host, identity, share_secret, verify_ssl
                        )
                    except ValueError as e:
                        return [TextContent(
                            type="text",
                            text=json.dumps({
                                "success": False,
                                "error": str(e)
                            }, indent=2)
                        )]
                
                # List encryption formats
                result = await self.voltage_client.list_encryption_formats()
                
                return [TextContent(
                    type="text",
                    text=json.dumps(result, indent=2)
                )]
            else:
                return [TextContent(
                    type="text",
                    text=json.dumps({
                        "success": False,
                        "error": f"Unknown tool: {name}"
                    }, indent=2)
                )]


# Create FastAPI app
app = FastAPI(
    title="Voltage SecureData MCP HTTP Server",
    description="HTTP server for Voltage SecureData encryption via MCP protocol",
    version="1.0.0"
)

# Global MCP server instance
mcp_server = VoltageSecureDataMCPServer()


# Pydantic models for request/response
class EncryptRequest(BaseModel):
    """Request model for encryption"""
    data_to_be_encrypted: str = Field(..., description="The data to be encrypted")
    encryption_format: str = Field(..., description="Encryption format (ssn, cc, email, auto, etc.)")
    field_name: Optional[str] = Field(default="data", description="Field name for the encrypted data")


class EncryptResponse(BaseModel):
    """Response model for encryption"""
    success: bool
    encrypted_data: Optional[str] = None
    format: Optional[str] = None
    voltage_format: Optional[str] = None
    original_data: Optional[str] = None
    original_length: Optional[int] = None
    encrypted_length: Optional[int] = None
    error: Optional[str] = None
    error_type: Optional[str] = None


class ToolInfo(BaseModel):
    """Tool information model"""
    name: str
    description: str
    inputSchema: Dict[str, Any]


@app.get("/")
async def root():
    """Root endpoint - API information"""
    return {
        "status": "running",
        "service": "Voltage SecureData MCP HTTP Server",
        "version": "1.0.0",
        "description": (
            "MCP HTTP server for Voltage SecureData encryption. "
            "Provides Format-Preserving Encryption (FPE) capabilities through REST API endpoints. "
            "AI agents can discover available tools via the /tools endpoint and use them to encrypt sensitive data."
        ),
        "endpoints": {
            "health": {
                "path": "/health",
                "method": "GET",
                "description": "Health check endpoint to verify server status and configuration"
            },
            "tools": {
                "path": "/tools",
                "method": "GET",
                "description": "List all available MCP tools with descriptions and input schemas for AI agent discovery"
            },
            "encrypt": {
                "path": "/encrypt",
                "method": "POST",
                "description": "Encrypt data using Voltage SecureData. Accepts data_to_be_encrypted, encryption_format, and optional field_name"
            },
            "formats": {
                "path": "/formats",
                "method": "GET",
                "description": "List all supported encryption formats from Voltage SDA policy file. Returns JSON array of available formats."
            }
        },
        "mcp_protocol": {
            "name": "voltage-securedata",
            "version": "1.0.0",
            "capabilities": ["tools"]
        }
    }


@app.get("/health")
async def health():
    """Health check endpoint"""
    try:
        # Try to load config to verify it's set up correctly
        mcp_server._load_config()
        return {
            "status": "healthy",
            "service": "Voltage SecureData MCP HTTP Server",
            "message": "Server is running and configuration is valid"
        }
    except ValueError as e:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "service": "Voltage SecureData MCP HTTP Server",
                "error": str(e),
                "message": "Server is running but configuration is missing or invalid"
            }
        )
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "service": "Voltage SecureData MCP HTTP Server",
                "error": str(e),
                "message": "Server encountered an error"
            }
        )


@app.get("/tools", response_model=list[ToolInfo])
async def list_tools():
    """
    List available MCP tools
    Equivalent to MCP list_tools call
    """
    try:
        # Return the tools directly (same as defined in _setup_handlers)
        # This provides comprehensive tool descriptions for AI agents
        tools = [
            Tool(
                name="encrypt_data",
                description=(
                    "Encrypt sensitive data using Voltage SecureData Format-Preserving Encryption (FPE). "
                    "This tool encrypts data while preserving its original format, making it suitable for "
                    "protecting sensitive information like SSNs, credit card numbers, email addresses, etc. "
                    "The encrypted data maintains the same structure and length as the original, allowing "
                    "seamless integration with existing systems without schema changes. "
                    "Supports various encryption formats including predefined formats (PREDEFINED::SSN, "
                    "PREDEFINED::EMAIL, etc.) and custom formats configured on your Voltage SDA server."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "data_to_be_encrypted": {
                            "type": "string",
                            "description": (
                                "The sensitive data to be encrypted. Examples: '123-45-6789' (SSN), "
                                "'test@example.com' (email), '4485-5561-5060-3428' (credit card), etc."
                            )
                        },
                        "encryption_format": {
                            "type": "string",
                            "description": (
                                "The encryption format to use. This can be:\n"
                                "- A predefined Voltage format: 'PREDEFINED::SSN', 'PREDEFINED::EMAIL', "
                                "'PREDEFINED::UNICODE_BASE32K', 'PREDEFINED::CREDITCARD', etc.\n"
                                "- A custom format name configured on your Voltage SDA server: 'sst-demo', 'custom-format', etc.\n"
                                "- Any format string that matches your Voltage SDA configuration.\n"
                                "The format determines how the data will be encrypted while preserving its structure."
                            ),
                            "examples": [
                                "PREDEFINED::UNICODE_BASE32K",
                                "PREDEFINED::SSN",
                                "PREDEFINED::EMAIL",
                                "sst-demo",
                                "SSN"
                            ]
                        },
                        "field_name": {
                            "type": "string",
                            "description": (
                                "Optional field name for the encrypted data. This is used for identification "
                                "purposes in the Voltage API request. Defaults to 'data' if not provided."
                            ),
                            "default": "data"
                        }
                    },
                    "required": ["data_to_be_encrypted", "encryption_format"],
                    "additionalProperties": False
                }
            ),
            Tool(
                name="list_encryption_formats",
                description=(
                    "List all supported encryption formats from the Voltage SDA policy file. "
                    "This tool retrieves the clientPolicy.xml file from the Voltage SDA server and extracts "
                    "all available encryption format names. Use this tool to discover which formats are "
                    "configured and available on your Voltage SDA server before encrypting data. "
                    "Returns a JSON array of format objects with name, type, and description."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {},
                    "required": [],
                    "additionalProperties": False
                }
            )
        ]
        
        return [
            ToolInfo(
                name=tool.name,
                description=tool.description,
                inputSchema=tool.inputSchema
            )
            for tool in tools
        ]
    except Exception as e:
        logger.error(f"Error listing tools: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error listing tools: {str(e)}")


@app.get("/formats", response_model=Dict[str, Any])
async def list_formats():
    """
    List all supported encryption formats from Voltage SDA policy file
    Equivalent to MCP call_tool("list_encryption_formats", ...)
    """
    try:
        # Initialize client if not already done
        if mcp_server.voltage_client is None:
            try:
                sda_host, identity, share_secret, verify_ssl = mcp_server._load_config()
                mcp_server.voltage_client = VoltageSecureDataClient(
                    sda_host, identity, share_secret, verify_ssl
                )
            except ValueError as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        # List encryption formats
        result = await mcp_server.voltage_client.list_encryption_formats()
        
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "Failed to retrieve formats"))
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing formats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/encrypt", response_model=EncryptResponse)
async def encrypt_data(request: EncryptRequest):
    """
    Encrypt data using Voltage SecureData
    Equivalent to MCP call_tool("encrypt_data", ...)
    """
    try:
        # Initialize client if not already done
        if mcp_server.voltage_client is None:
            try:
                sda_host, identity, share_secret, verify_ssl = mcp_server._load_config()
                mcp_server.voltage_client = VoltageSecureDataClient(
                    sda_host, identity, share_secret, verify_ssl
                )
            except ValueError as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        # Perform encryption
        result = await mcp_server.voltage_client.encrypt_data(
            request.data_to_be_encrypted,
            request.encryption_format,
            request.field_name
        )
        
        return EncryptResponse(**result)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error encrypting data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/mcp/call_tool")
async def mcp_call_tool(tool_name: str, arguments: Dict[str, Any]):
    """
    Generic MCP tool call endpoint
    Accepts tool name and arguments, returns tool result
    """
    try:
        # Call the MCP tool handler
        result = await mcp_server.server.call_tool(tool_name, arguments)
        
        # Extract text content from result
        if result and len(result) > 0:
            content_text = result[0].text
            try:
                return json.loads(content_text)
            except json.JSONDecodeError:
                return {"content": content_text}
        else:
            return {"error": "No result from tool"}
            
    except Exception as e:
        logger.error(f"Error calling tool {tool_name}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error calling tool: {str(e)}")


if __name__ == "__main__":
    import sys
    
    # Get port from environment or default to 8000
    port = int(os.getenv("MCP_SERVER_PORT", "8000"))
    host = os.getenv("MCP_SERVER_HOST", "0.0.0.0")
    
    logger.info(f"Starting Voltage SecureData MCP HTTP Server on {host}:{port}")
    logger.info(f"SSE endpoint: http://{host}:{port}/sse")
    logger.info(f"Health check: http://{host}:{port}/health")
    
    uvicorn.run(app, host=host, port=port, log_level="info")
