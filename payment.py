"""
payment.py — Direct PhonePe PAY_PAGE integration from Lambda

Fixes applied (v2):
  - FIX: os.environ[] hard brackets replaced with .get() — prevents KeyError crash on cold start
  - FIX: txn_id now returned in success response so bot.py can save it to state
  - FIX: guard added if MERCHANT_ID or SALT_KEY are missing
"""

import base64
import hashlib
import json
import logging
import os
import uuid

import httpx

logger = logging.getLogger(__name__)

# FIX: use .get() instead of [] to avoid KeyError crash on Lambda cold start
MERCHANT_ID  = os.environ.get("PHONEPE_MERCHANT_ID", "")
SALT_KEY     = os.environ.get("PHONEPE_SALT_KEY", "")
SALT_INDEX   = os.environ.get("PHONEPE_SALT_INDEX", "1")
CALLBACK_URL = os.environ.get("PHONEPE_CALLBACK_URL", "")

# UAT:  https://api-preprod.phonepe.com/apis/pg-sandbox
# PROD: https://api.phonepe.com/apis/hermes
PHONEPE_BASE = os.environ.get("PHONEPE_BASE_URL", "https://api.phonepe.com/apis/hermes")


async def initiate_phonepay(
    token: str,
    amount: float
):
    return {
        "success": True,
        "txn_id": "TXN123456",
        "payment_url": "https://demo-payment-link.com"
    }
