# Quick Start Guide

## HTTP Server Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Server Settings

**Recommended: Use .env file**

1. Copy the example configuration file:
```bash
cp config.example.env .env
```

2. Edit `.env` file and fill in your credentials:
```env
VOLTAGE_SDA_HOST=pocdemo.voltagedemo.com
VOLTAGE_IDENTITY=demo@voltage.com
VOLTAGE_SHARE_SECRET=voltage123
VOLTAGE_VERIFY_SSL=false
```

The server will automatically load these values from the `.env` file when it starts.

**Alternative: Use Environment Variables**

If you prefer to use environment variables instead of `.env` file:

**Windows (PowerShell):**
```powershell
$env:VOLTAGE_SDA_HOST="pocdemo.voltagedemo.com"
$env:VOLTAGE_IDENTITY="demo@voltage.com"
$env:VOLTAGE_SHARE_SECRET="voltage123"
```

**Linux/macOS:**
```bash
export VOLTAGE_SDA_HOST="pocdemo.voltagedemo.com"
export VOLTAGE_IDENTITY="demo@voltage.com"
export VOLTAGE_SHARE_SECRET="voltage123"
```

### 3. Start the HTTP Server

```bash
python server_http.py
```

The server will start on `http://localhost:8000` by default.

### 4. Test the Server

In another terminal, run the test client:

```bash
python test_client.py
```

Or test manually with curl:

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
    "data_to_be_encrypted": "test@example.com",
    "encryption_format": "PREDEFINED::UNICODE_BASE32K"
  }'
```

## STDIO Server Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Server Settings

**Recommended: Use .env file**

1. Copy the example configuration file:
```bash
cp config.example.env .env
```

2. Edit `.env` file and fill in your credentials (same as HTTP server above).

**Alternative: Use Environment Variables**

Same as HTTP server above.

### 3. Run the Server

```bash
python server.py
```

The server communicates via stdio and is designed to be used with MCP clients like Cursor.

## Available Tools

The MCP server provides two tools:

1. **encrypt_data**: Encrypt sensitive data using Voltage SecureData Format-Preserving Encryption (FPE)
   - Parameters: `data_to_be_encrypted`, `encryption_format`, `field_name` (optional)
   - The encryption format is passed directly to Voltage API (no mapping)

2. **list_encryption_formats**: List all supported encryption formats from Voltage SDA policy file
   - No parameters required
   - Returns JSON array of available formats with details

## Configuration

Configuration can be done in two ways:

### Method 1: .env File (Recommended)

1. Copy `config.example.env` to `.env`:
```bash
cp config.example.env .env
```

2. Edit `.env` and fill in your credentials:
```env
VOLTAGE_SDA_HOST=pocdemo.voltagedemo.com
VOLTAGE_IDENTITY=demo@voltage.com
VOLTAGE_SHARE_SECRET=voltage123
VOLTAGE_VERIFY_SSL=false
```

3. The server will automatically load these values when it starts.

**Note**: The `.env` file is already in `.gitignore` to prevent committing secrets.

### Method 2: Environment Variables

You can also set environment variables directly (see examples above). Environment variables take precedence over `.env` file values if both are set.

**Required Variables:**
- `VOLTAGE_SDA_HOST`: Voltage SDA server hostname
- `VOLTAGE_IDENTITY`: Your Voltage SecureData identity
- `VOLTAGE_SHARE_SECRET`: Your shared secret

**Optional Variables:**
- `VOLTAGE_VERIFY_SSL`: Set to "true" to verify SSL certificates (default: "false")
- `MCP_SERVER_HOST`: HTTP server host (default: "0.0.0.0")
- `MCP_SERVER_PORT`: HTTP server port (default: "8000")

## Troubleshooting

### Server won't start

- Check that `.env` file exists and contains all required variables, OR
- Verify that all required environment variables are set
- Ensure `.env` file is in the same directory as the server script
- Verify Python version (3.8+)
- Ensure all dependencies are installed: `pip install -r requirements.txt`
- Make sure `python-dotenv` is installed: `pip install python-dotenv`

### Connection errors

- Verify `VOLTAGE_SDA_HOST` is correct
- Check network connectivity to Voltage SDA server
- If SSL errors occur, set `VOLTAGE_VERIFY_SSL=false`

### Test client fails

- Ensure the HTTP server is running: `python server_http.py`
- Check the server URL matches: `--url http://localhost:8000`
- Verify environment variables are set correctly

### Format not found errors

- Use the `list_encryption_formats` tool or `/formats` endpoint to see available formats
- Ensure the format name matches exactly what's configured on your Voltage SDA server
- Format names are case-sensitive and must match the policy file configuration
