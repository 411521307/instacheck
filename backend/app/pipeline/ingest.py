import ipaddress
import socket
from urllib.parse import urlparse

import httpx
import trafilatura

from app.config import settings


def validate_public_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL must use http or https")
    host = parsed.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith((".localhost", ".local")):
        raise ValueError("Local URLs are not allowed")
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            addresses = [ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, None)]
        except OSError as exc:
            raise ValueError("URL host could not be resolved") from exc
    if any(not address.is_global for address in addresses):
        raise ValueError("Private or non-public URLs are not allowed")
    return value


async def ingest(input_type: str, content: str) -> tuple[str, list[str]]:
    if input_type != "url":
        return " ".join(content.split())[: settings.max_input_chars], []
    url = validate_public_url(content)
    warnings: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds, follow_redirects=False) as client:
            response = await client.get(
                url,
                headers={"User-Agent": "AILabFactChecker/1.0 (educational project; https://www.mediawiki.org/wiki/API:Etiquette)"},
            )
            response.raise_for_status()
        text = trafilatura.extract(response.text, url=url) or ""
        if not text:
            warnings.append("Article extraction returned no readable text.")
        return text[: settings.max_input_chars], warnings
    except (httpx.HTTPError, ValueError) as exc:
        raise ValueError(f"Could not retrieve URL: {exc}") from exc
