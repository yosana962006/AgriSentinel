"""NDMA SACHET India Common Alerting Protocol (CAP) public RSS parser."""

import xml.etree.ElementTree as ET
from typing import Any

import httpx

SACHET_ALL_INDIA_RSS = "https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml"


def fetch_ndma_sachet_alerts(limit: int = 20) -> dict[str, Any]:
    """Fetch and parse official NDMA SACHET public RSS/CAP items where XML is returned."""
    headers = {"User-Agent": "AgriSentinel/0.1 (Agricultural Decision Support)"}
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        response = client.get(SACHET_ALL_INDIA_RSS, headers=headers)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        raw_text = response.text

    alerts: list[dict[str, Any]] = []
    parse_note: str | None = None

    stripped = raw_text.lstrip()
    if stripped.startswith("<?xml") or stripped.startswith("<rss"):
        try:
            root = ET.fromstring(raw_text)
            for item in root.findall("./channel/item")[:limit]:
                alerts.append(
                    {
                        "title": item.findtext("title"),
                        "category": item.findtext("category"),
                        "link": item.findtext("link"),
                        "pub_date": item.findtext("pubDate"),
                        "description": item.findtext("description"),
                    }
                )
        except ET.ParseError as exc:
            parse_note = f"XML parse error: {exc}"
    else:
        parse_note = (
            "Endpoint returned non-RSS/HTML-wrapped content (likely XSLT/portal page); "
            "requires CAP JSON/HTML extraction fallback."
        )

    return {
        "source": "NDMA SACHET (Official India CAP Alerts)",
        "url": SACHET_ALL_INDIA_RSS,
        "content_type": content_type,
        "measurement_type": "official_warning",
        "alert_count": len(alerts),
        "alerts": alerts,
        "parse_note": parse_note,
    }
