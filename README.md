# ⚡ EV Charging WhatsApp Bot

A production-ready **WhatsApp chatbot** for EV (Electric Vehicle) charging management, built on **AWS Lambda** with **DynamoDB** state management and the **Meta Cloud API**.

Users can find nearby chargers, start/stop charging sessions, manage their wallet, and make payments — all through WhatsApp, in **English** or **Hindi**.


---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Conversation Flow](#conversation-flow)
- [Environment Variables](#environment-variables)
- [AWS Setup](#aws-setup)
  - [DynamoDB Table](#dynamodb-table)
  - [Lambda IAM Permissions](#lambda-iam-permissions)
  - [Lambda Deployment](#lambda-deployment)
- [API Endpoints Used](#api-endpoints-used)
- [Payment Flow (PhonePe)](#payment-flow-phonepe)
- [Security Features](#security-features)
- [Module Reference](#module-reference)
- [Changelog](#changelog)
- [Troubleshooting](#troubleshooting)

---

## Features

| Feature | Description |
|---------|-------------|
| 🌐 **Bilingual** | Full Hindi + English support with language selection |
| 📱 **OTP Login** | Mobile number + OTP authentication via company API |
| 👤 **User Registration** | New users prompted for name + email |
| 📍 **Find Chargers** | Location-based nearby charger discovery |
| 🔌 **Connector Selection** | View station details, pick connector by type/status |
| ⚡ **Start/Stop Sessions** | Charge by kWh, by ₹ amount, or fixed ₹50 |
| 📊 **Live Status** | Real-time session metrics (kWh, cost, power) |
| 💰 **Wallet Management** | Check balance, view transaction history |
| 💳 **Add Money** | PhonePe payment integration (₹200, ₹500, or custom amount) |
| ❓ **FAQ System** | Interactive help topics with bilingual answers |
| 🔒 **Secure** | HMAC-SHA256 webhook verification, no PII in logs |

---

## Architecture

```
┌──────────────┐    Webhook     ┌──────────────────┐
│  WhatsApp    │───────────────►│  API Gateway     │
│  (Meta)      │◄───────────────│  (AWS)           │
└──────────────┘    Messages    └────────┬─────────┘
                                         │
                                         ▼
                                ┌──────────────────┐
                                │  AWS Lambda      │
                                │  lambda_handler  │
                                │     ├─ bot.py    │
                                │     ├─ company   │
                                │     │  _api.py   │
                                │     ├─ payment   │
                                │     │  .py       │
                                │     ├─ whatsapp  │
                                │     │  .py       │
                                │     └─ state     │
                                │        _store.py │
                                └───┬─────────┬────┘
                                    │         │
                          ┌─────────▼──┐  ┌───▼──────────┐
                          │ DynamoDB   │  │ Company API  │
                          │ (State)    │  │ (EV Backend) │
                          └────────────┘  └──────┬───────┘
                                                 │
                                          ┌──────▼───────┐
                                          │   PhonePe    │
                                          │  (Payments)  │
                                          └──────────────┘
```

---

## Project Structure

```
├── lambda_handler.py   # AWS Lambda entry point — routes GET/POST, verifies webhook signatures
├── bot.py              # Main conversation engine — all states, menus, localized strings, FAQ
├── company_api.py      # EV backend API client — login, OTP, stations, sessions, wallet
├── payment.py          # PhonePe PAY_PAGE payment initiation
├── state_store.py      # DynamoDB-backed conversation state with TTL + retry logic
├── whatsapp.py         # Meta Cloud API message senders (text, buttons, list, location)
└── README.md           # This file
```

---

## Guide for AWS Lambda setup

setup git file : https://github.com/dhruvsaini0001/AWS_LAMBDA.git


Blog:  https://druvionai.blogspot.com/2025/11/aws-lambda-setup-guide-with-api-gateway.html
## Conversation Flow

```
User sends "hi"
  │
  ▼
🌐 Language Selection (English / हिंदी)
  │
  ▼
📱 Enter 10-digit mobile number
  │
  ▼
📲 OTP sent → Enter 6-digit OTP
  │
  ├─ Existing user → ✅ Welcome back! → 🏠 Home Menu
  │
  └─ New user → Enter Name → Enter Email → 🏠 Home Menu
                                              │
               ┌──────────────────────────────┤
               │              │               │
               ▼              ▼               ▼
         ⚡ Find Charger  💳 Add Money    ❓ Help & FAQ
               │              │               │
               ▼              │               ▼
         📍 Share Location    │         📋 Select Topic
               │              │               │
               ▼              │               ▼
         📋 Station List      │         💬 Answer + More FAQs
               │              │
               ▼              ▼
         🔌 Connector List    ┌─────────────────────┐
               │              │ ₹200 / ₹500 / Other │
               ▼              └──────────┬──────────┘
         ⚡ Charge Options               │
         (₹50 / kWh / ₹ Amt)            ▼
               │              🔗 PhonePe Payment Link
               ▼                         │
    ┌─ Low Balance? ──┐                  ▼
    │    ▼             │         "done" → ✅ Payment Confirmed
    │  💳 Add Money    │
    │                  │
    └──────────────────┘
               │
               ▼
         🔌 Charging Started
               │
         ┌─────┴─────┐
         │           │
    📊 Status    🛑 Stop
         │           │
         ▼           ▼
    Live Metrics   Confirm?
                     │
               ┌─────┴─────┐
               │           │
          Yes, Stop    No, Continue
               │
               ▼
         ✅ Session Ended
         🧾 Invoice emailed
               │
               ▼
         🏠 Home Menu
```

### Global Commands (available anytime)

| Command | Action |
|---------|--------|
| `hi`, `hello`, `hey`, `start`, `नमस्ते`, `हाय` | Restart conversation |
| `menu`, `cancel`, `home`, `मेनू` | Return to home menu |
| `support` | Show support contact info |
| `status` / `check_status` | Check live charging status (during session) |

---

## Environment Variables

### Required (7 variables)

| Key | Value | Where to Find |
|-----|-------|---------------|
| `WHATSAPP_VERIFY_TOKEN` | Any secret string e.g. `evbot2024` | You choose |
| `WHATSAPP_PHONE_NUMBER_ID` | Your phone number ID | Meta → WhatsApp → API Setup |
| `WHATSAPP_ACCESS_TOKEN` | Permanent system user token | Meta → Business Manager → System Users |
| `WHATSAPP_APP_SECRET` | Your app secret | Meta → App Settings → Basic → App Secret |
| `WHATSAPP_API_VERSION` | `v19.0` | Fixed value |
| `DYNAMODB_TABLE` | `ev_bot_state` | Your DynamoDB table name |
| `EV_BASE_URL` | `https://api.yourcompany.com` | Your EV backend base URL |
| `EV_DOMAIN` | `yourcompany` | Domain field used in login API |

### Optional (PhonePe Direct Integration)

| Key | Value | Notes |
|-----|-------|-------|
| `PHONEPE_MERCHANT_ID` | Your PhonePe merchant ID | Only if using direct PhonePe |
| `PHONEPE_SALT_KEY` | Your PhonePe salt key | Only if using direct PhonePe |
| `PHONEPE_SALT_INDEX` | `1` (default) | PhonePe salt index |
| `PHONEPE_CALLBACK_URL` | Your callback URL | PhonePe redirect after payment |
| `PHONEPE_BASE_URL` | `https://api.phonepe.com/apis/hermes` | Use preprod URL for testing |

> **Note:** If your company backend handles PhonePe logic via `/v1/user/payment/initiate-phonepev2`, no PhonePe credentials are needed in Lambda.

---

## AWS Setup

### DynamoDB Table

1. Go to **AWS Console → DynamoDB → Create Table**
2. **Table name**: `ev_bot_state` (must match `DYNAMODB_TABLE` env var)
3. **Partition key**: `phone` (type: **String**)
4. Leave everything else as default (On-demand capacity is fine)
5. After creation → **Additional settings** → Enable **TTL** → Set attribute name: `ttl`

#### Table Schema

| Attribute | Type | Description |
|-----------|------|-------------|
| `phone` | String (PK) | WhatsApp phone number |
| `state` | String (JSON) | Serialized conversation state |
| `ttl` | Number | Unix timestamp — auto-expires after 30 min inactivity |

### Lambda IAM Permissions

Add this inline policy to your Lambda execution role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:DeleteItem"
      ],
      "Resource": "arn:aws:dynamodb:YOUR_REGION:YOUR_ACCOUNT_ID:table/ev_bot_state"
    }
  ]
}
```

Replace `YOUR_REGION` (e.g. `ap-south-1`) and `YOUR_ACCOUNT_ID` with your values.

### Lambda Deployment

1. Install dependencies into a local folder:
   ```bash
   pip install httpx boto3 -t ./package
   ```
2. Copy all `.py` files into `./package`
3. Zip the package:
   ```bash
   cd package && zip -r ../ev_bot_lambda.zip .
   ```
4. Upload `ev_bot_lambda.zip` to Lambda
5. Set handler to: `lambda_handler.lambda_handler`
6. Set runtime: **Python 3.11+**
7. Set timeout: **30 seconds** (recommended)
8. Set memory: **256 MB** (recommended)
9. Configure all environment variables listed above

### Python Dependencies

```
httpx
boto3
```

> `boto3` is pre-installed in the Lambda runtime but pin it in `requirements.txt` for reproducibility.

---

## API Endpoints Used

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/v1/user/login` | Send OTP to mobile number |
| POST | `/v1/user/verify-otp` | Verify OTP, returns user info + auth token |

### User Profile

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/v1/user/profile` | Get user profile details |
| POST | `/v1/user/user/update` | Update name and email |

### Stations & Chargers

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/v1/user/stations/nearest?lat=&lng=` | Find nearby stations |
| GET | `/v1/user/stations/details?uid=` | Get station details + connectors |
| GET | `/v1/user/station/search?search=` | Search stations by name |

### Sessions

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/v1/user/sessions/start/{evse_uid}` | Start charging session |
| POST | `/v1/user/sessions/stop/{session_id}` | Stop charging session |
| GET | `/v1/user/sessions/on-going-data?authorization_reference=` | Live session metrics |
| POST | `/v1/user/sessions/on-going` | Get session by ID |
| GET | `/v1/user/sessions/billing-details/{id}` | Invoice/billing details |

### Wallet

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/v1/user/wallet/info` | Wallet balance + transaction history |

### Other

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/v1/user/bookmark/save` | Save/remove favourite station |
| GET | `/v1/user/bookmark` | List bookmarked stations |
| GET | `/v1/user/promocode?promo_type=` | Get active promo codes |
| POST | `/v1/user/promocodes/verify` | Verify a promo code |
| GET | `/v1/user/vehicles` | Get EV models |
| POST | `/v1/user/vehicles/save` | Register a vehicle |

---

## Payment Flow (PhonePe)

```
User taps "Add Money"
  → Bot shows ₹200 / ₹500 / Other Amount buttons
  → User selects amount (or enters custom amount, min ₹10)
  → Lambda calls POST /v1/user/payment/initiate-phonepev2
  → Bot sends PhonePe payment URL to user on WhatsApp
  → User pays on PhonePe (link expires in 20 min)
  → User sends "done" (or "paid" / "ok" / "हो गया") on WhatsApp
  → Lambda calls GET /v1/user/wallet/info
  → If balance increased → ✅ Payment confirmed, show new balance
  → If unchanged → ⏳ "Payment not confirmed yet, try again"
```

Payment is also triggered automatically if wallet balance is too low when the user tries to start a charging session.

### Payment Amount Field

If your API uses a different field name than `"amount"` in the payment request body (e.g. `"recharge_amount"`), open `payment.py` and update:

```python
payload = {"amount": amount}   # ← change "amount" to match your API
```

---

## Security Features

| Feature | Implementation |
|---------|----------------|
| **Webhook Verification** | HMAC-SHA256 signature verified on every POST using raw bytes |
| **No PII in Logs** | Phone numbers and message content are never logged |
| **Session TTL** | DynamoDB items auto-expire after 30 min inactivity |
| **IAM Auth** | No credentials in code or env vars for AWS services |
| **Token Expiry** | User tokens expire with session TTL |
| **Fail Closed** | Missing `APP_SECRET` → all requests rejected |
| **Retry Logic** | DynamoDB reads/writes retry once with 0.5s backoff |
| **WA Send Retry** | WhatsApp API calls retry once on 5xx with 1s backoff |
| **Env Var Check** | All required env vars validated at cold start |

### How to get WHATSAPP_APP_SECRET

1. Go to [developers.facebook.com](https://developers.facebook.com) → Your App
2. App Settings → Basic → App Secret → Show → Copy

---

## Module Reference

### `lambda_handler.py` — Lambda Entry Point

- Routes `GET` requests for webhook verification (Meta challenge/response)
- Routes `POST` requests for incoming messages
- Verifies HMAC-SHA256 signature on every POST
- Handles API Gateway v1 and v2 payload formats
- Parses message types: `text`, `interactive` (button/list), `location`
- Validates all required env vars at cold start

### `bot.py` — Conversation Engine

- **902 lines** of stateful conversation logic
- 16 conversation states (see `Step` class in `state_store.py`)
- Full bilingual strings (English + Hindi) in `STRINGS` dict
- FAQ data with 5 topics + back navigation
- Helper functions: mobile/email validation, greeting detection, auth check
- UI senders: `send_welcome()`, `send_home()`, `send_faq()`, `send_add_money_menu()`
- Payment helpers: `initiate_payment()`
- Charging helper: `_start_charging()` with low-balance detection
- Main handler: `handle_message(phone, text)` — single entry point for all messages

### `company_api.py` — EV Backend API Client

- All HTTP calls use `httpx.AsyncClient` with 15–20s timeouts
- Auth endpoints: `login_user()`, `verify_otp()`
- Profile: `get_user_profile()`, `update_user_profile()`
- Stations: `fetch_nearby_chargers()`, `fetch_station_details()`, `search_stations()`
- Connector helper: `extract_connectors()` — flattens nested EVSE structure
- Sessions: `start_session()`, `stop_session()`, `get_session_status()`, `get_session_details()`, `get_billing_details()`
- Wallet: `get_wallet_info()`
- Extras: bookmarks, promo codes, vehicles
- Formatting helpers: `format_station_list()`, `format_connector_list()`

### `payment.py` — PhonePe Integration

- Direct PhonePe PAY_PAGE flow (Base64 payload + SHA256 checksum)
- Supports UAT and production endpoints
- Returns payment URL + transaction ID for audit trail
- Graceful handling of missing credentials

### `state_store.py` — DynamoDB State Management

- **16 conversation steps** defined in `Step` class
- Synchronous DynamoDB operations wrapped in async via `run_in_executor()`
- Retry logic: 1 retry with 0.5s backoff on transient failures
- `update_state()` accepts pre-loaded state to avoid redundant reads
- 30-minute TTL for automatic session expiry
- Reuses boto3 client across warm Lambda invocations

### `whatsapp.py` — Meta Cloud API Sender

- `send_text()` — Plain text with WhatsApp markdown support
- `send_buttons()` — Up to 3 quick-reply buttons
- `send_list()` — List picker with up to 10 rows
- `send_location_request()` — Native location sharing prompt
- All sends retry once on 5xx errors with 1s backoff

---

## Conversation States

| State | Description |
|-------|-------------|
| `START` | Initial state, show welcome + language selection |
| `AWAITING_OTP` | Waiting for mobile number or OTP input |
| `AWAITING_NAME` | New user — collecting full name |
| `AWAITING_EMAIL` | New user — collecting email address |
| `HOME` | Main menu — Find Charger / Add Money / Help |
| `AWAITING_LOCATION` | Waiting for user to share GPS location |
| `STATION_LIST` | Displaying nearby stations list |
| `CONNECTOR_LIST` | Displaying connectors for selected station |
| `AWAITING_CHARGE_AMT` | Waiting for charge method selection |
| `AWAITING_KWH_INPUT` | Waiting for kWh value input |
| `AWAITING_CUSTOM_CHARGE_AMT` | Waiting for custom ₹ amount for charging |
| `CHARGING` | Active charging session |
| `AWAITING_STOP_CONFIRM` | Confirming stop action |
| `AWAITING_PAYMENT` | Waiting for user to complete payment + send "done" |
| `AWAITING_CUSTOM_PAY_AMT` | Waiting for custom wallet recharge amount |

---

## Changelog

### v3 (Current)

- **FIX**: `update_state()` now accepts pre-loaded state dict — avoids double DynamoDB reads
- **FIX**: `FIND_CHARGER` handler only triggers on explicit button press — no longer catches unrecognised text at HOME
- **FIX**: Station list row IDs use only UID — names with underscores no longer break parsing
- **FIX**: kWh low-balance estimate uses real connector price from state (not hardcoded ×8)
- **FIX**: `selected_connector_price` saved to state when connector is selected
- **FIX**: Removed false `async/await` on boto3 calls — uses `run_in_executor()` wrappers
- **FIX**: Added retry logic (0.5s backoff) on DynamoDB transient failures
- **FIX**: HMAC computed on raw bytes before string decode (matches Meta's signature)
- **FIX**: `hmac.new()` uses positional args for cross-version Python compatibility

### v2

- **CRITICAL**: Station + connector handlers unindented — were dead code inside AWAITING_LOCATION block
- **CRITICAL**: Station name-match fallback no longer clobbers `s_uid`/`s_name` with re-split
- **FIX**: Connector status check now case-insensitive
- **FIX**: `authorization_reference` saved after session start (status polling now works)
- **FIX**: `pending_txn_id` saved after payment initiation
- **FIX**: `wallet_balance_ts` reset to 0 after payment confirmed (cache invalidated)
- **FIX**: Home menu now shows Help & FAQ button
- **FIX**: `print()` calls replaced with `logger.info/error`

### v4+ Patches

- **FIX**: Connectors sorted before saving to state — CONN_0/CONN_1 indices now match between WhatsApp UI and DynamoDB
- **FIX**: `start_session()` uses `evse_uid` in URL path (not station UID) — resolved "Invalid EVSE" error
- **FIX**: Custom amount entry added for both charging and wallet recharge flows

---

## Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| "Invalid EVSE" on start session | Station UID used in URL instead of EVSE UID | Fixed in v4 — `evse_uid` now used in path |
| Wrong connector selected | Connector indices mismatched between UI and state | Fixed in v4 — connectors sorted before saving |
| "Session expired" message | DynamoDB TTL expired (30 min inactivity) | User sends "hi" to re-authenticate |
| Payment not confirming | User hasn't completed payment on PhonePe | Send "done" again after completing payment |
| Webhook verification fails | Wrong `WHATSAPP_VERIFY_TOKEN` or `WHATSAPP_APP_SECRET` | Verify env vars match Meta dashboard |
| "MISSING ENV VARS" in logs | Required environment variables not set | Set all 7 required env vars in Lambda config |
| Bot not responding | Lambda timeout too low | Increase to 30 seconds |

---

## License

Private / Internal Use

---

> **Built with ❤️ for EV Charging — Powered by WhatsApp, AWS Lambda & DynamoDB**
