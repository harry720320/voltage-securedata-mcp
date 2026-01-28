# Voltage SecureData MCP Server

A Model Context Protocol (MCP) server that provides encryption functionality using Voltage SecureData REST API.

## Features

- Encrypt data using Voltage SecureData Format-Preserving Encryption (FPE)
- List all supported encryption formats from Voltage SDA policy file
- Support for multiple encryption formats (SSN, credit card, email, phone, custom formats, etc.)
- Secure authentication using Identity and Shared Secret
- Standard MCP protocol interface
- HTTP REST API for easy integration
- Comprehensive tool descriptions for AI agent discovery

## Prerequisites

- Python 3.8 or higher
- Access to a Voltage SecureData Appliance (SDA) server
- Valid Voltage SecureData credentials (Identity and Shared Secret)

## Installation

1. Clone or download this repository

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Configuration

The MCP server can be configured using either a `.env` file (recommended) or environment variables.

### Method 1: Using .env File (Recommended)

1. Copy the example configuration file:
```bash
cp config.example.env .env
```

2. Edit the `.env` file and fill in your credentials:
```env
VOLTAGE_SDA_HOST=pocdemo.voltagedemo.com
VOLTAGE_IDENTITY=demo@voltage.com
VOLTAGE_SHARE_SECRET=voltage123
VOLTAGE_VERIFY_SSL=false
```

3. The server will automatically load these values when it starts.

**Note**: The `.env` file is already in `.gitignore` to prevent committing secrets to version control.

### Method 2: Using Environment Variables

**Windows (PowerShell):**
```powershell
$env:VOLTAGE_SDA_HOST="pocdemo.voltagedemo.com"
$env:VOLTAGE_IDENTITY="demo@voltage.com"
$env:VOLTAGE_SHARE_SECRET="voltage123"
$env:VOLTAGE_VERIFY_SSL="false"  # Optional, defaults to false
```

**Linux/macOS:**
```bash
export VOLTAGE_SDA_HOST="pocdemo.voltagedemo.com"
export VOLTAGE_IDENTITY="demo@voltage.com"
export VOLTAGE_SHARE_SECRET="voltage123"
export VOLTAGE_VERIFY_SSL="false"  # Optional, defaults to false
```

**Note**: Environment variables take precedence over `.env` file values if both are set.

### Configuration Parameters

- `VOLTAGE_SDA_HOST`: The hostname of your Voltage SDA server (e.g., `pocdemo.voltagedemo.com`)
  - The server will automatically construct the full URL as: `https://voltage-pp-0000.{SDA_HOST}/vibesimple/rest/v1/protect-fields`
- `VOLTAGE_IDENTITY`: Your Voltage SecureData identity (typically in email format, e.g., `demo@voltage.com`)
- `VOLTAGE_SHARE_SECRET`: Your shared secret for authentication (e.g., `voltage123`)
- `VOLTAGE_VERIFY_SSL`: (Optional) Set to `"true"` to verify SSL certificates, `"false"` to disable (default: `false`)
- `MCP_SERVER_HOST`: (Optional, HTTP server only) Server host (default: `0.0.0.0`)
- `MCP_SERVER_PORT`: (Optional, HTTP server only) Server port (default: `8000`)

## Usage

### Running the Server

This project provides two server implementations:

#### 1. STDIO Server (for MCP clients like Cursor)

The server communicates via stdio (standard input/output) as per MCP protocol:

```bash
python server.py
```

#### 2. HTTP Server (for HTTP-based clients)

The HTTP server exposes REST API endpoints for encryption:

```bash
python server_http.py
```

The server will start on `http://0.0.0.0:8000` by default. You can configure the host and port using environment variables:

```bash
export MCP_SERVER_HOST="0.0.0.0"
export MCP_SERVER_PORT="8000"
python server_http.py
```

**HTTP Server Endpoints:**
- `GET /` - API information
- `GET /health` - Health check
- `GET /tools` - List available MCP tools
- `GET /formats` - List all supported encryption formats from Voltage SDA policy file
- `POST /encrypt` - Encrypt data (main endpoint)
- `POST /mcp/call_tool` - Generic MCP tool call endpoint

### MCP Client Configuration

#### For STDIO Server (Cursor, etc.)

To use this server with an MCP client (like Cursor), add the following to your MCP configuration:

```json
{
  "mcpServers": {
    "voltage-securedata": {
      "command": "python",
      "args": ["path/to/server.py"],
      "env": {
        "VOLTAGE_SDA_HOST": "pocdemo.voltagedemo.com",
        "VOLTAGE_IDENTITY": "demo@voltage.com",
        "VOLTAGE_SHARE_SECRET": "voltage123",
        "VOLTAGE_VERIFY_SSL": "false"
      }
    }
  }
}
```

#### For HTTP Server

The HTTP server can be accessed via REST API. Example using curl:

```bash
# Health check
curl http://localhost:8000/health

# List tools
curl http://localhost:8000/tools

# List encryption formats
curl http://localhost:8000/formats

# Encrypt data
curl -X POST http://localhost:8000/encrypt \
  -H "Content-Type: application/json" \
  -d '{
    "data_to_be_encrypted": "123-45-6789",
    "encryption_format": "SSN",
    "field_name": "ssn_field"
  }'
```

### Testing the HTTP Server

A test client script is provided to validate the HTTP server:

```bash
python test_client.py --url http://localhost:8000
```

The test client will:
1. Check server health
2. List available tools
3. List encryption formats from Voltage SDA policy file
4. Test encryption with various formats (SSN, email, auto, etc.)

Options:
- `--url`: MCP server URL (default: http://localhost:8000)
- `--skip-health`: Skip health check test
- `--skip-tools`: Skip tools listing test
- `--skip-formats`: Skip encryption formats listing test

### Available Tools

#### encrypt_data

Encrypts data using Voltage SecureData Format-Preserving Encryption (FPE). This tool encrypts data while preserving its original format, making it suitable for protecting sensitive information like SSNs, credit card numbers, email addresses, etc.

**Parameters:**
- `data_to_be_encrypted` (string, required): The sensitive data to be encrypted. Examples: '123-45-6789' (SSN), 'test@example.com' (email), '4485-5561-5060-3428' (credit card), etc.
- `encryption_format` (string, required): The encryption format to use. This can be:
  - A predefined Voltage format: `PREDEFINED::SSN`, `PREDEFINED::EMAIL`, `PREDEFINED::UNICODE_BASE32K`, `PREDEFINED::CREDITCARD`, etc.
  - A custom format name configured on your Voltage SDA server: `sst-demo`, `custom-format`, etc.
  - Any format string that matches your Voltage SDA configuration (e.g., `SSN`, `CC`, `sst-demo`)
  - **Note**: The format is passed directly to Voltage API without any mapping or transformation
- `field_name` (string, optional): Field name for the encrypted data (default: `"data"`)

**Note**: Use the `list_encryption_formats` tool to discover available formats on your Voltage SDA server before encrypting data.

**Example (STDIO/MCP):**
```json
{
  "data_to_be_encrypted": "123-45-6789",
  "encryption_format": "ssn",
  "field_name": "ssn_field"
}
```

**Example (HTTP REST API):**
```bash
curl -X POST http://localhost:8000/encrypt \
  -H "Content-Type: application/json" \
  -d '{
    "data_to_be_encrypted": "123-45-6789",
    "encryption_format": "SSN",
    "field_name": "ssn_field"
  }'
```

**Response:**
```json
{
  "success": true,
  "encrypted_data": "987-65-4321",
  "format": "SSN",
  "voltage_format": "SSN",
  "original_data": "123-45-6789",
  "original_length": 11,
  "encrypted_length": 11
}
```

#### list_encryption_formats

Lists all supported encryption formats from the Voltage SDA policy file. This tool retrieves the `clientPolicy.xml` file from the Voltage SDA server and extracts all available encryption format names. Use this tool to discover which formats are configured and available on your Voltage SDA server before encrypting data.

**Parameters:**
- None (no parameters required)

**Example (HTTP REST API):**
```bash
curl http://localhost:8000/formats
```

**Response:**
```json
{
  "success": true,
  "formats": [
    {
      "name": "CC",
      "type": "Credit Card",
      "inputType": "CC",
      "algorithm": "FFX",
      "description": "Input type: CC; Algorithm: FFX"
    },
    {
      "name": "SSN",
      "type": "SSN",
      "inputType": "SSN",
      "algorithm": "FFX",
      "description": "Input type: SSN; Algorithm: FFX"
    },
    {
      "name": "sst-demo",
      "type": "Tokenization",
      "inputType": "CC",
      "algorithm": "FFX",
      "protectionType": "Stateless-Tokenization-2",
      "description": "Input type: CC; Algorithm: FFX; Protection: Stateless-Tokenization-2"
    }
  ],
  "count": 20,
  "policy_url": "https://voltage-pp-0000.{host}/policy/clientPolicy.xml"
}
```

The response includes:
- `formats`: Array of format objects with name, type, inputType, algorithm, and description
- `count`: Total number of formats found
- `policy_url`: URL of the policy file used

## API Endpoint

The server uses the Voltage SecureData REST API endpoint:
- `POST https://voltage-pp-0000.{SDA_HOST}/vibesimple/rest/v1/protect-fields`

The request includes:
- **Authorization Header**: VSAuth format with Base64-encoded shared secret
  - Format: `VSAuth vsauth_method="sharedSecret",vsauth_data="{base64_secret}",vsauth_identity_ascii="{identity}",vsauth_version="200"`
- **Body**: JSON with `fields` array containing field name, format, and data array
  ```json
  {
    "fields": [
      {
        "fieldName": "field_name",
        "format": "PREDEFINED::SSN",
        "data": ["data_to_encrypt"]
      }
    ]
  }
  ```

**Note:** This implementation matches the Voltage SecureData REST API format as used in the reference `protect.py` script.

## Error Handling

The server handles various error scenarios:
- Missing configuration parameters
- HTTP errors from the Voltage SDA server
- Network connection errors
- Invalid encryption formats

All errors are returned in a structured JSON format with error details.

## Security Notes

- Never commit `.env` files or configuration files containing secrets to version control
- Store credentials securely using environment variables or secure credential management systems
- Ensure network communication with Voltage SDA is over HTTPS
- Regularly rotate shared secrets as per your organization's security policies

## Troubleshooting

### Configuration Errors

If you see errors about missing configuration:
- If using `.env` file: Verify the file exists and contains all required variables
- If using environment variables: Verify all three required variables are set
- Check that the `.env` file is in the same directory as the server script
- Ensure `python-dotenv` is installed: `pip install python-dotenv`
- Check that the environment variables are available in the process running the server

### Connection Errors

If you encounter connection errors:
- Verify the `VOLTAGE_SDA_HOST` is correct and accessible
- Check network connectivity to the Voltage SDA server
- The server automatically constructs the full URL as `https://voltage-pp-0000.{SDA_HOST}/vibesimple/rest/v1/protect-fields`
- If SSL verification fails, set `VOLTAGE_VERIFY_SSL=false` (default)

### Authentication Errors

If authentication fails:
- Verify `VOLTAGE_IDENTITY` and `VOLTAGE_SHARE_SECRET` are correct
- Check that your credentials have the necessary permissions
- Contact your Voltage SecureData administrator if issues persist

## License

This project is provided as-is for integration with Voltage SecureData.

## Support

For issues related to:
- **MCP Server**: Check the server logs and error messages
- **Voltage SecureData**: Consult your Voltage SecureData documentation or administrator
- **MCP Protocol**: Refer to the MCP protocol documentation
