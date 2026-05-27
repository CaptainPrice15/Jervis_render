from __future__ import annotations

import json as json_module
import urllib.parse
import urllib.request
import urllib.error
import ssl
from typing import Any


def http_request(
    method: str = "GET",
    url: str = "",
    headers: dict[str, str] | None = None,
    body: str | None = None,
    timeout: int = 15,
) -> str:
    if not url:
        return "No URL provided."
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    req_headers = {
        "User-Agent": "JervisAgent/1.0",
        "Accept": "application/json, text/plain, */*",
    }
    if headers:
        req_headers.update(headers)

    method = method.upper()
    data = None
    if body and method in ("POST", "PUT", "PATCH"):
        data = body.encode("utf-8")
        if "Content-Type" not in req_headers:
            req_headers["Content-Type"] = "application/json"

    ctx = ssl.create_default_context()

    try:
        req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            status = resp.status
            raw = resp.read(500_000)
            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type:
                try:
                    parsed = json_module.loads(raw)
                    body_text = json_module.dumps(parsed, indent=2, default=str)
                except json_module.JSONDecodeError:
                    body_text = raw.decode("utf-8", errors="replace")
            else:
                body_text = raw.decode("utf-8", errors="replace")

        lines = [f"HTTP {status} {url}", ""]
        # Show response headers summary
        lines.append(f"Content-Type: {content_type}")
        lines.append(f"Content-Length: {len(raw)}")
        lines.append("")
        lines.append(body_text[:5000])
        return "\n".join(lines)
    except urllib.error.HTTPError as e:
        detail = e.read(2000).decode("utf-8", errors="replace") if e.fp else ""
        return f"HTTP {e.code} {e.reason}: {url}\n{detail[:1000]}"
    except urllib.error.URLError as e:
        return f"URL Error for {url}: {e.reason}"
    except Exception as e:
        return f"Request error: {e}"
