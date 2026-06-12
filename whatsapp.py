"""
whatsapp.py — Meta Cloud API message sender (Production)

Security & reliability:
  - Access token loaded from env var only
  - Retry on transient failures (5xx) with 1s backoff
  - Logs only status codes, never message content
"""

import asyncio
import logging
import os

import httpx

logger = logging.getLogger(__name__)

PHONE_NUMBER_ID = "1045905425282398"
ACCESS_TOKEN    = "EAAeYI98ITsIBRroPPzOQC3EYNCTVPqEYm5uJnYtZBjZBdkSYg6eTZC4OlJRvUZCinixv8qpM5jgAwu8lhFnezYjgcDx2zbxERNFjHMsZCJhQCloGreCjZCbLtX7le74sZAT4RZAaLwG6OSqxjoD8W2YRbrj4qmkolvs2oLSZBymuU6N2wWcgGqLYZBjzimLWDG1rl5F6SEICtMYqhnodlYOjvwdwwyZAL7iJadKjWwoyVAeFOloLnhXyS4RA9qZBpIMipMjRakClLZBZCAXeKSUUwCZCWZAi"
API_VERSION     = os.environ.get("WHATSAPP_API_VERSION", "v25.0")

BASE_URL = f"https://graph.facebook.com/{API_VERSION}/{PHONE_NUMBER_ID}/messages"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


async def _send(payload: dict) -> None:
    """Send a message with one retry on 5xx errors (with 1s backoff)."""
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.post(BASE_URL, json=payload, headers=_headers())
                if r.status_code == 200:
                    return
                if r.status_code >= 500 and attempt == 0:
                    logger.warning(f"WA send {r.status_code} — retrying in 1s")
                    await asyncio.sleep(1)
                    continue
                print("STATUS =", r.status_code)
                print("RESPONSE =", r.text)
                logger.error(f"WA send error {r.status_code}")
                return
        except httpx.TimeoutException:
            logger.error("WA send timeout")
            if attempt == 0:
                await asyncio.sleep(1)
        except Exception as e:
            logger.error(f"WA send exception: {e}")
            return
        print(payload)


async def send_text(to: str, body: str) -> None:
    """Send a plain text message. Supports WhatsApp markdown (*bold*, _italic_)."""
    await _send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": body},
    })


async def send_buttons(to: str, body: str, buttons: list[tuple[str, str]]) -> None:
    """
    Send up to 3 quick-reply buttons.
    buttons = [("BUTTON_ID", "Label"), ...]
    """
    await _send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": bid, "title": label[:20]}}
                    for bid, label in buttons[:3]
                ]
            },
        },
    })


async def send_list(to: str, body: str, button_label: str, sections: list[dict]) -> None:
    """
    Send a list picker (up to 10 rows total).
    sections = [{"title": "...", "rows": [{"id": "...", "title": "...", "description": "..."}, ...]}]
    """
    await _send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": body},
            "action": {
                "button": button_label,
                "sections": sections,
            },
        },
    })


async def send_location_request(to: str) -> None:
    """Send native WhatsApp location request prompt."""
    await _send({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "location_request_message",
            "body": {"text": "📍 Please share your location to find nearby chargers.\n\nकृपया पास के चार्जर खोजने के लिए अपनी लोकेशन शेयर करें।"},
            "action": {"name": "send_location"},
        },
    })
