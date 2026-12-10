# SAPI — Sekai API

A lightweight Flask-based API providing image utilities, YouTube lookups, web helpers, and text/data processing tools.

> [!WARNING]
> **Platform Compatibility**
>
> SAPI has only been tested and launched on **Linux**.
>
> Windows support has not been tested or verified. Running SAPI on Windows may cause unexpected issues, especially with the setup scripts, system dependencies, Gunicorn, and Cloudflare Tunnel integration.
>
> Linux is currently the only officially tested platform. Windows users should expect potential compatibility issues.

## Features

- Lightweight Flask-based API.
- Image processing and caption utilities.
- YouTube Data API v3 integration.
- Web utilities and URL handling.
- Text and data processing helpers.
- Built-in API documentation.
- Optional API key authentication.
- Cloudflare Tunnel integration.
- SSRF protection and bounded resource usage.
- Interactive browser-based API tester.

## Requirements

- Linux (only tested platform).
- Python and `venv` support.
- Required system libraries (installed by `setup.sh`).
- Internet connection for external API features.
- Optional: YouTube Data API v3 key.
- Optional: Cloudflare Tunnel configuration.

## Installation & Usage

Clone the repository and enter its directory using one of the following methods.

**Using Git:**

```bash
git clone https://github.com/sekaiservices/SAPI sekai_api
cd sekai_api
```

**Using GitHub CLI (`gh`):**

```bash
gh repo clone sekaiservices/SAPI sekai_api
cd sekai_api
```

Make the scripts executable:

```bash
chmod +x setup.sh run.sh
```

Run the setup script:

```bash
./setup.sh
```

The setup script automatically:

1. Installs required Python, virtual environment, and system dependencies.
2. Installs Python packages from the requirements file.
3. Installs the Anton font used by the `/caption` endpoint.
4. Sets up the environment.
5. Starts the API using `run.sh`.

**Note:** `setup.sh` is safe to run multiple times.

### Starting the API manually

Once the environment has been created, you can start the API directly:

```bash
./run.sh
```

By default, the server:
- Uses the `.venv` Python environment.
- Runs with 1–2 Gunicorn workers.
- Automatically recycles workers.
- Limits request bodies to 1 MB.
- Binds to `127.0.0.1:8088`.

### Accessing the API

Once the server is running:

| Resource | URL |
| --- | --- |
| API Documentation | http://127.0.0.1:8088/docs |
| Health Check | http://127.0.0.1:8088/health |

The documentation page provides the full endpoint reference.

## Configuration

All configuration is defined in `core/config.py`.

Configuration values can be overridden through the project's `.env` file or actual environment variables.

**Environment variables always take priority over `.env` values.**

The project uses a small standard-library `.env` parser and does not require `python-dotenv`.

### Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `SAPI_HOST` | `127.0.0.1` | Gunicorn bind address. |
| `SAPI_PORT` | `8088` | API listening port. |
| `SAPI_WORKERS` | `1` | Number of Gunicorn workers (maximum 2). |
| `SAPI_MAX_REQUESTS` | `1000` | Requests handled before worker recycling. |
| `SAPI_MAX_REQUESTS_JITTER` | `100` | Randomized worker recycling offset. |
| `SAPI_TIMEOUT` | `30` | Gunicorn worker timeout. |
| `SAPI_GRACEFUL_TIMEOUT` | `30` | Graceful shutdown timeout. |
| `SAPI_KEEP_ALIVE` | `2` | Keep-alive timeout. |
| `SAPI_API_KEY` | Set in `.env` (`sapi_…`) | Optional API authentication using `X-API-Key` or `Bearer` authorization. `/docs` and `/health` remain public. |
| `SAPI_TRUSTED_PROXIES` | `1` | ProxyFix trusted proxy hops. |
| `YT_KEY` | Unset | YouTube Data API v3 key. YouTube endpoints return HTTP 503 without it. |
| `SAPI_REQUEST_TIMEOUT` | `6.0` | Upstream request timeout in seconds. |
| `SAPI_CONNECT_TIMEOUT` | `3.0` | Upstream connection timeout in seconds. |
| `SAPI_MAX_REDIRECTS` | `5` | Maximum redirects, with SSRF validation on every hop. |
| `SAPI_MAX_DOWNLOAD_BYTES` | `8388608` | Maximum upstream response size (8 MiB). |
| `SAPI_MAX_JSON_BYTES` | `1048576` | Request body / JSON output limit (1 MiB). |
| `SAPI_MAX_TEXT_CHARS` | `100000` | Maximum text input length. |
| `SAPI_CACHE_TTL` | `300` | In-memory cache lifetime in seconds. |
| `SAPI_CACHE_MAX_ENTRIES` | `256` | Maximum number of cache entries. |
| `SAPI_MAX_IMAGE_PIXELS` | `20000000` | Maximum Pillow image pixel count. |
| `SAPI_MAX_IMAGE_BYTES` | `8388608` | Maximum image size (8 MiB). |
| `SAPI_ANTON_FONT` | `assets/fonts/Anton-Regular.ttf` | Font used by `/caption`. |
| `SAPI_CLOUDFLARED_ENABLED` | `true` | Automatically starts Cloudflare Tunnel alongside the API. |
| `SAPI_CLOUDFLARED_TOKEN` | Unset | Cloudflare Tunnel token. |
| `SAPI_CLOUDFLARED_CONFIG` | Unset | Path to a local Cloudflare Tunnel configuration file. |

To change a setting, edit the corresponding value in `.env` or export an environment variable before starting the API.

## Cloudflare Tunnel & Custom Domain

SAPI supports optional Cloudflare Tunnel integration, allowing you to expose your local API through a custom domain without directly exposing your server.

### 1. Create a Cloudflare Tunnel

Create a tunnel through the Cloudflare Zero Trust dashboard and install `cloudflared` on your Linux server.

### 2. Configure DNS

Route your domain to the tunnel:

```bash
cloudflared tunnel route dns <tunnel-name> api.example.com
```

Alternatively, create a CNAME record pointing to:

```text
<tunnel-id>.cfargotunnel.com
```

### 3. Configure the Tunnel

You can authenticate using either a tunnel token or a local configuration file.

**Option A — Tunnel Token**

Set the following in `.env`:

```env
SAPI_CLOUDFLARED_TOKEN=your-tunnel-token
```

**Option B — Local Configuration**

Create a `config.yml`:

```yaml
tunnel: <tunnel-id>
credentials-file: /home/example/.cloudflared/<tunnel-id>.json

ingress:
  - hostname: api.example.com
    service: http://127.0.0.1:8088
  - service: http_status:404
```

### 4. Start SAPI

Cloudflare Tunnel integration is enabled by default in `.env`.

When running `./run.sh`, the API and Cloudflare Tunnel are started together and stopped together.

If neither a tunnel token nor a configuration file is explicitly provided, SAPI automatically checks:

```text
~/.cloudflared/config.yml
/etc/cloudflared/config.yml
```

If no valid configuration is found, `run.sh` displays a warning and continues running the API locally.

### Proxy Support

Flask ProxyFix is enabled for the following headers:

- `X-Forwarded-For`
- `X-Forwarded-Proto`
- `X-Forwarded-Host`
- `X-Forwarded-Port`

The number of trusted proxy hops is configurable through `SAPI_TRUSTED_PROXIES`.

## Security

SAPI includes several protections designed to reduce the risks associated with external requests and resource-intensive operations.

### SSRF Protection

Outbound URLs are validated before requests are made:

- Only HTTP and HTTPS URLs are accepted.
- URLs containing credentials are rejected.
- Private, loopback, link-local, CGNAT, and reserved IP ranges are blocked.
- Resolved IP addresses are checked before connecting.
- Connections are made to the validated IP while preserving the original hostname for SNI and the `Host` header.
- Redirects are revalidated at every hop.

### Resource Limits

Additional protections include:

- Maximum upstream response sizes.
- Maximum JSON request and output sizes.
- Maximum text input length.
- Maximum image byte size.
- Pillow decompression pixel limits.
- Bounded in-memory TTL caching.
- Automatic worker recycling.

HTTP responses and Pillow image objects are properly closed after use.

## Running Tests

Run the unit test suite using:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

**Note:** Tests should currently be run in a Linux environment. Windows test compatibility has not been verified.

## Interactive API Tester

SAPI includes a small browser-based API testing interface.

Start it with:

```bash
python test.py
```

By default, the interface runs at:

```text
http://127.0.0.1:8089
```

You can specify a custom port:

```bash
python test.py 9000
```

### Features

- Supports all 34 API endpoints.
- Enter a custom API base URL.
- Configure your API key.
- Automatically populated required and optional parameters.
- Edit request parameters before sending.
- Submit custom raw JSON request bodies.
- View HTTP status codes.
- Measure request timing.
- Inspect response headers.
- View API responses, including image previews.

### Security

The interactive tester binds exclusively to `127.0.0.1`.

It sends requests only to the API URL entered by the user and does not proxy requests through an external service.

---

## Platform Support

| Platform | Status |
| --- | --- |
| Linux | <badge color="success">Tested</badge> |
| Windows | <badge color="warning">Not tested</badge> |
| macOS | <badge color="danger">Not tested / Never will be</badge> |

Linux is currently the only tested and supported environment. Other platforms may work, but compatibility is not guaranteed.

## License

This project is licensed under the [MIT License](LICENSE).
