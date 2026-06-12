"""
company_api.py — Real API integration for EV Charging WhatsApp Bot

All endpoints extracted from the mobile-cpo Postman collection.
Authentication: Bearer token (received from verify-otp, stored in Redis per user).
"""

import os
import httpx
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── Config from environment ───────────────────────────────────────────────────
BASE_URL = os.environ.get("EV_BASE_URL", "").rstrip("/")
DOMAIN   = os.environ.get("EV_DOMAIN", "")


# ─────────────────────────────────────────────
# AUTH ENDPOINTS
# ─────────────────────────────────────────────

async def login_user(mobile_no):
    return {
        "success": True,
        "message": "OTP sent"
    }


async def verify_otp(mobile_no, otp):
    return {
        "success": True,
        "token": "demo_token",
        "uid": "123",
        "name": "Demo User"
    }

# ─────────────────────────────────────────────
# USER PROFILE
# ─────────────────────────────────────────────

async def get_user_profile(token: str) -> dict:
    """
    GET /v1/user/profile
    Returns user profile details.
    """
    url = f"{BASE_URL}/v1/user/profile"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"get_user_profile HTTP error: {e.response.status_code}")
        return {"success": False, "message": f"HTTP error {e.response.status_code}"}
    except Exception as e:
        logger.error(f"get_user_profile error: {e}")
        return {"success": False, "message": str(e)}


async def update_user_profile(token: str, name: str, email: str) -> dict:
    """
    POST /v1/user/user/update
    Update user's name and email.
    """
    url = f"{BASE_URL}/v1/user/user/update"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"name": name, "email": email}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"update_user_profile error: {e}")
        return {"success": False, "message": str(e)}


# ─────────────────────────────────────────────
# STATION / CHARGER ENDPOINTS
# ─────────────────────────────────────────────

    return [
        {
            "name": "Ecoplug Alwar Station",
            "distance": "1.2 km",
            "connector": "CCS2",
            "status": "Available"
        },
        {
            "name": "Ecoplug Jaipur Highway",
            "distance": "3.5 km",
            "connector": "Type 2",
            "status": "Available"
        }
    ]

    return {
        "wallet_balance": 500
    }


async def fetch_station_details(token: str, uid: str) -> Optional[dict]:
    """
    GET /v1/user/stations/details?uid=
    Returns station detail with connectors grouped by EVSE.
    Response includes:
      - data.evses: { "EVSE_ID": { connectors: [...], charger_name, price, ... } }
      - wallet.balance
      - instant_charging

    Connector fields: evses_uid, status, label, connector_id, type, price, price_label, max_electric_power
    """
    if uid in ["station_1", "station_2"]:
        return {
            "success": True,

            "wallet": {
                "balance": 5000
            },

            "instant_charging": 1,

            "data": {
                "evses": {
                    "EVSE1": {
                        "charger_name": "Demo Charger",
                        "connectors": [
                            {
                                "connector_id": 1,
                                "label": "CCS2",
                                "type": "DC",
                                "status": "Available",
                                "price": 15,
                                "price_label": "₹15",
                                "max_electric_power": 60,
                                "evses_uid": "demo_evse_1"
                            }
                        ]
                    }
                }
            }
        }

    url = f"{BASE_URL}/v1/user/stations/details"
    headers = {"Authorization": f"Bearer {token}"}
    params = {"uid": uid}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()
            if data.get("success"):
                return data
            return None
    except httpx.HTTPStatusError as e:
        logger.error(f"fetch_station_details HTTP error: {e.response.status_code}")
        return None
    except Exception as e:
        logger.error(f"fetch_station_details error: {e}")
        return None

def extract_connectors(station_details: dict) -> list[dict]:
    """
    Helper: Flattens the nested evses structure into a flat list of connectors.
    Each item: { evse_key, charger_name, connector_id, label, type, status, price, price_label, max_electric_power }
    """
    connectors = []
    if not station_details or not station_details.get("data"):
        return connectors

    evses = station_details["data"].get("evses", {})
    for evse_key, evse_data in evses.items():
        charger_name = evse_data.get("charger_name", evse_key)
        for conn in evse_data.get("connectors", []):
            # FIX: Use the connector's own evses_uid (UUID) — not the EVSE dict key.
            # The dict key is e.g. "IN*test001" but the API expects the UUID like
            # "aefdb19e-327b-48bb-8f57-bdd2952fa43c" which is in conn["evses_uid"].
            connectors.append({
                "evse_key": evse_key,
                "charger_name": charger_name,
                "connector_id": conn.get("connector_id"),
                "label": conn.get("label", f"Connector {conn.get('connector_id')}"),
                "type": conn.get("type", "Unknown"),
                "status": conn.get("status", "Unknown"),
                "price": conn.get("price", 0),
                "price_label": conn.get("price_label", "₹0"),
                "max_electric_power": conn.get("max_electric_power", 0),
                "evses_uid": conn.get("evses_uid", evse_key),
            })
    return connectors


async def search_stations(token: str, query: str) -> list[dict]:
    """
    GET /v1/user/station/search?search=
    Search stations by name.
    """
    url = f"{BASE_URL}/v1/user/station/search"
    headers = {"Authorization": f"Bearer {token}"}
    params = {"search": query}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()
            if data.get("success") and isinstance(data.get("data"), list):
                return data["data"]
            return []
    except Exception as e:
        logger.error(f"search_stations error: {e}")
        return []

# ─────────────────────────────────────────────
# SESSION ENDPOINTS
# ─────────────────────────────────────────────

async def start_session(token: str,
    station_uid: str,
    connector_id: str,
    charge_type: str = "units",
    charging_value: int = 3,
    instant_charging: int = 1,
    evse_uid: str = ""
) -> dict:

    # DEMO MODE
    import uuid

    if station_uid in ["station_1", "station_2"]:

        session_id = f"SESSION_{uuid.uuid4().hex[:6]}"
        auth_id = f"AUTH_{uuid.uuid4().hex[:6]}"

        return {
            "success": True,
            "id": session_id,
            "authorization_reference": auth_id,
            "message": "Charging started"
        }
    """
    POST /v1/user/sessions/start/{station_uid}
    Starts a charging session.
    Returns: { "message": "Transaction start", "id": <session_id>, "success": true }

    FIX v8: Use evse_uid in URL path instead of station_uid.
    The Postman collection shows UUIDs in the path that correspond to
    EVSE UIDs, not station UIDs. "Invalid EVSE" was caused by passing
    the station UID where the API expected the EVSE UID.
    """
    # Use evse_uid in URL path when available; fall back to station_uid
    path_uid = evse_uid if evse_uid else station_uid
    url = f"{BASE_URL}/v1/user/sessions/start/{path_uid}"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "charge_type": charge_type,
        "charging_value": charging_value,
        "instant_charging": instant_charging,
        "connector_id": str(connector_id),
    }
    logger.info(f"start_session url={url} payload={payload} (station_uid={station_uid}, evse_uid={evse_uid})")
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            if not data.get("success"):
                logger.error(f"start_session API error: {data}")
            return data
    except httpx.HTTPStatusError as e:
        logger.error(f"start_session HTTP error: {e.response.status_code} — {e.response.text}")
        return {"success": False, "message": f"HTTP error {e.response.status_code}"}
    except Exception as e:
        logger.error(f"start_session error: {e}")
        return {"success": False, "message": str(e)}

async def stop_session(token: str, session_id: int) -> dict:
    if session_id == "SESSION123":
        return {
            "success": True,
            "message": "Stopped"
        }
    """
    POST /v1/user/sessions/stop/{session_id}
    Stops the active charging session.
    Returns: { "message": "Transaction stop", "id": <session_id>, "success": true }
    """
    url = f"{BASE_URL}/v1/user/sessions/stop/{session_id}"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(url, headers=headers)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"stop_session HTTP error: {e.response.status_code} — {e.response.text}")
        return {"success": False, "message": f"HTTP error {e.response.status_code}"}
    except Exception as e:
        logger.error(f"stop_session error: {e}")
        return {"success": False, "message": str(e)}


async def get_session_status(token, authorization_reference):

    import random
    if authorization_reference.startswith("AUTH_"):
        return {
            "success": True,
            "data": {
                "unit": random.randint(5, 40),
                "amount": random.randint(100, 600),
                "power_output": 60,
                "status": "ACTIVE"
            }
        }
    """
    GET /v1/user/sessions/on-going-data?authorization_reference=
    Polls live session metrics (units consumed, cost, status).
    Returns: {
        "data": { "unit", "amount", "co2", "soc", "power_output", "status" },
        "success": true
    }
    status values: "ACTIVE", "COMPLETED", "PENDING"
    """
    url = f"{BASE_URL}/v1/user/sessions/on-going-data"
    headers = {"Authorization": f"Bearer {token}"}
    params = {"authorization_reference": authorization_reference}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as e:
        logger.error(f"get_session_status HTTP error: {e.response.status_code}")
        return {"success": False, "data": {}}
    except Exception as e:
        logger.error(f"get_session_status error: {e}")
        return {"success": False, "data": {}}


async def get_session_details(token: str, session_id: int) -> dict:
    """
    POST /v1/user/sessions/on-going
    Get full session object by session ID.
    Body: { "id": "104220" }
    Returns full transaction record including authorization_reference.
    """
    url = f"{BASE_URL}/v1/user/sessions/on-going"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"id": str(session_id)}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"get_session_details error: {e}")
        return {"success": False, "data": {}}


async def get_billing_details(token: str, session_id: int) -> dict:
    """
    GET /v1/user/sessions/billing-details/{id}
    Returns invoice/billing details for a completed session.
    Fields: gst_number, invoice_number, cost, igst, cgst, sgst, total_cost, units, connector, etc.
    """
    url = f"{BASE_URL}/v1/user/sessions/billing-details/{session_id}"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"get_billing_details error: {e}")
        return {"success": False, "data": {}}


# ─────────────────────────────────────────────
# WALLET
# ─────────────────────────────────────────────

async def get_wallet_info(token: str) -> dict:
    """
    GET /v1/user/wallet/info
    Returns wallet balance + payment history.
    wallet.balance = current balance (float)
    """
    return {
        "wallet": {
            "balance": 5000
        }
    }


# ─────────────────────────────────────────────
# BOOKMARKS
# ─────────────────────────────────────────────

async def save_bookmark(token: str, location_uid: str, status: int = 1) -> dict:
    """
    POST /v1/user/bookmark/save
    Save (status=1) or remove (status=0) a station from favourites.
    """
    url = f"{BASE_URL}/v1/user/bookmark/save"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"location_uid": location_uid, "status": status}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"save_bookmark error: {e}")
        return {"success": False, "message": str(e)}


async def get_bookmarks(token: str) -> list[dict]:
    """
    GET /v1/user/bookmark
    Returns list of user's bookmarked/favourite stations.
    """
    url = f"{BASE_URL}/v1/user/bookmark"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
            if data.get("success") and isinstance(data.get("data"), list):
                return data["data"]
            return []
    except Exception as e:
        logger.error(f"get_bookmarks error: {e}")
        return []


# ─────────────────────────────────────────────
# PROMO CODES
# ─────────────────────────────────────────────

async def get_promo_codes(token: str, promo_type: str = "recharge") -> list[dict]:
    """
    GET /v1/user/promocode?promo_type=recharge
    Returns active promo codes.
    """
    url = f"{BASE_URL}/v1/user/promocode"
    headers = {"Authorization": f"Bearer {token}"}
    # Use query params only — GET with a body is unreliable across proxies
    params = {"promo_type": promo_type}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            data = response.json()
            return data.get("data", [])
    except Exception as e:
        logger.error(f"get_promo_codes error: {e}")
        return []


async def verify_promo_code(token: str, promo_code: str) -> dict:
    """
    POST /v1/user/promocodes/verify
    Verifies a promo code.
    Returns: { "data": {...}, "message": "Coupon Applied!", "success": true }
    """
    url = f"{BASE_URL}/v1/user/promocodes/verify"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"promo": promo_code}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"verify_promo_code error: {e}")
        return {"success": False, "message": str(e)}


# ─────────────────────────────────────────────
# VEHICLES
# ─────────────────────────────────────────────

async def get_vehicles(token: str) -> dict:
    """
    GET /v1/user/vehicles
    Returns all available EV models grouped by brand.
    """
    url = f"{BASE_URL}/v1/user/vehicles"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"get_vehicles error: {e}")
        return {"success": False, "data": {}}


async def save_vehicle(token: str, vehicle_id: int, regno: str) -> dict:
    """
    POST /v1/user/vehicles/save
    Register a vehicle to the user account.
    """
    url = f"{BASE_URL}/v1/user/vehicles/save"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"vehicle_id": vehicle_id, "regno": regno}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()
    except Exception as e:
        logger.error(f"save_vehicle error: {e}")
        return {"success": False, "message": str(e)}


# ─────────────────────────────────────────────
# UTILITY HELPERS
# ─────────────────────────────────────────────

def format_station_list(stations: list[dict], max_count: int = 5) -> str:
    """Format a list of stations for WhatsApp display."""
    if not stations:
        return "No stations found nearby."

    lines = []
    for i, s in enumerate(stations[:max_count], 1):
        dist = s.get("distance", 0)
        dist_str = f"{dist:.1f} km" if dist else "0 km"
        status = s.get("status", "Unknown")
        status_icon = "🟢" if status == "Available" else "🔴"
        name = s.get("name", "Unknown")
        city = s.get("city", "")
        lines.append(f"{i}. {status_icon} *{name}*\n   📍 {city} — {dist_str}")

    return "\n\n".join(lines)


def format_connector_list(connectors: list[dict]) -> str:
    """Format a list of connectors for WhatsApp display."""
    if not connectors:
        return "No connectors available at this station."

    lines = []
    for i, c in enumerate(connectors, 1):
        status = c.get("status", "Unknown")
        status_icon = "🟢" if status in ("Available", "Online") else "🔴"
        label = c.get("label", f"Connector {i}")
        ctype = c.get("type", "")
        price = c.get("price_label", "")
        power = c.get("max_electric_power", 0)
        lines.append(f"{i}. {status_icon} *{label}* ({ctype})\n   ⚡ {power} kW | {price}/unit")

    return "\n\n".join(lines)

async def fetch_nearby_chargers(*args, **kwargs):
    return [
        {
            "uid": "station_1",
            "name": "Ecoplug Alwar Station",
            "city": "Alwar"
        },
        {
            "uid": "station_2",
            "name": "Ecoplug Highway Charger",
            "city": "Alwar"
        }
    ]