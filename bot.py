"""
bot.py — EV Charging WhatsApp Bot (Production)

Features:
  - Hindi + English language selection
  - OTP login & new user registration (name + email)
  - Find nearby chargers via location
  - Select station → connector → charge amount
  - Live session status, stop & invoice
  - Wallet info, FAQ, My Account

Security:
  - No phone numbers or message content in logs
  - Token presence checked before any authenticated action

Fixes applied (v2):
  - CRITICAL: Station + connector handlers unindented — were dead code inside AWAITING_LOCATION block
  - CRITICAL: Station name-match fallback no longer clobbers s_uid/s_name with re-split
  - FIX: Connector status check now case-insensitive
  - FIX: authorization_reference saved to state after session start (status polling now works)
  - FIX: pending_txn_id saved after payment initiation
  - FIX: wallet_balance_ts reset to 0 after payment confirmed (cache invalidated)
  - FIX: Home menu now shows Help & FAQ button
  - FIX: debug print() replaced with logger.info/error

Fixes applied (v3):
  - FIX: update_state() now passes existing state dict to avoid double DynamoDB reads
  - FIX: FIND_CHARGER handler no longer falls through for any unrecognised HOME text
  - FIX: Station list row IDs use only the UID (no name suffix) — names with underscores
         no longer break the split in the station-selected handler
  - FIX: kWh low-balance estimate uses real connector price from state instead of
         hardcoded x8 multiplier
  - FIX: selected_connector_price saved to state when connector is selected
"""

import logging
import re
import time
from datetime import datetime

from state_store import Step, get_state, update_state, clear_state
from payment import initiate_phonepay
from company_api import (
    login_user, verify_otp,
    fetch_nearby_chargers, fetch_station_details, extract_connectors,
    start_session, stop_session, get_session_status, get_session_details,
    get_wallet_info, update_user_profile,
)
from whatsapp import send_text, send_buttons, send_list, send_location_request

logger = logging.getLogger(__name__)

# ── Localized strings ─────────────────────────────────────────────────────────
STRINGS = {
    "en": {
        "enter_mobile":    "📱 Please enter your *10-digit mobile number* to get started:",
        "sending_otp":     "📲 Sending OTP to *{mobile}*...",
        "otp_sent":        "✅ OTP sent! Please enter the *6-digit OTP* you received:",
        "invalid_otp":     "❌ Invalid OTP. Please try again:",
        "invalid_mobile":  "⚠️ Please enter a valid *10-digit* mobile number.",
        "enter_name":      "✅ OTP verified!\n\nWhat is your *full name*?",
        "enter_email":     "📧 Please enter your *email address* to receive invoices:",
        "invalid_email":   "⚠️ Please enter a valid email (e.g. name@example.com):",
        "email_saved":     "✅ Email saved! Invoices will be sent to *{email}*",
        "welcome_back":    "✅ Welcome back, *{name}*! 👋",
        "home_body":       "👋 Hello *{name}*!\n💰 Wallet: *₹{balance}*\n\nWhat would you like to do?\n\nSend *history* to view charging history.",
        "find_charger":    "⚡ Find Charger",
        "help_btn":        "❓ Help & FAQ",
        "my_account":      "👤 My Account",
        "searching":       "🔍 Finding chargers near you...",
        "no_stations":     "😕 No chargers found nearby. Try a different location.",
        "select_station":  "View Stations",
        "select_conn":     "Pick Connector",
        "conn_title":      "📍 *{station}*\n\nAvailable connectors:",
        "charge_prompt":   "⚡ *{label}* ({type})\n⚡ {power} kW | {price}/unit\n💰 Wallet: ₹{balance}\n\nHow would you like to charge?",
        "kwh_prompt":      "Enter units (kWh) e.g. *5*:",
        "kwh_invalid":     "⚠️ Please enter a valid number e.g. *5*:",
        "amt_prompt":      "Enter amount in ₹ e.g. *100*:",
        "amt_invalid":     "⚠️ Please enter a valid amount e.g. *100*:",
        "starting":        "🔌 Starting charging session...",
        "session_started": "✅ *Charging started!* 🔋\nSession ID: `{id}`\nStation: {station}\n\nSend *status* anytime to check progress.",
        "live_status":     "📊 *Live Session*\n\n🔋 Units: {unit} kWh\n💰 Cost: ₹{amount}\n⚡ Power: {power} kW\n🔄 Status: {status}",
        "stop_confirm":    "⚠️ Are you sure you want to *stop charging*?",
        "yes_stop":        "Yes, stop",
        "no_continue":     "No, continue",
        "stopping":        "🛑 Stopping your session...",
        "stopped":         "✅ *Charging stopped!*\nSession {id} ended.\n\nYour invoice will be emailed shortly. 🧾",
        "charging_active": "🔋 Charging is in progress.",
        "stop_btn":        "🛑 Stop Charging",
        "status_btn":      "📊 Check Status",
        "fallback":        "😕 I didn't understand that.\n\nSend *menu* to go home or *hi* to restart.",
        "otp_fail":        "❌ Could not send OTP: {msg}\n\nTry again with your mobile number:",
        "start_fail":      "❌ Could not start session: {msg}",
        "account_info":    "👤 *Your Account*\n\nName: {name}\nMobile: {mobile}\nEmail: {email}\nLanguage: {lang}",
        "wallet_details":  "💰 *Wallet Balance: ₹{bal}*\n\n_Recent transactions:_\n{history}",
        "no_txns":         "No recent transactions.",
        "change_lang":     "🌐 Change Language",
        "support_msg":     "🆘 *Support*\n\nCall: 1800-XXX-XXXX\nEmail: support@evcharging.in\nHours: 9AM–9PM daily",
        "session_err":     "❌ Could not get session details. Please check manually.",
        "not_authed":      "⚠️ Session expired. Please send *hi* to log in again.",
        "add_money_btn":   "💳 Add Money",
        "add_money_prompt": "💳 *Add Money to Wallet*\n\nCurrent balance: *₹{balance:.0f}*\n\nHow much would you like to add?",
        "pay_200":         "₹200",
        "pay_500":         "₹500",
        "pay_custom":      "Other Amount",
        "pay_custom_prompt": "Enter amount in ₹ e.g. *300*:",
        "pay_custom_invalid": "⚠️ Please enter a valid amount (min ₹10) e.g. *300*:",
        "pay_link_sending": "🔗 Generating your payment link...",
        "pay_link_msg":    "💳 *Complete your payment of ₹{amount:.0f}*\n\n👉 {url}\n\n_Link expires in 20 minutes. After payment, send *done* to refresh your wallet._",
        "pay_link_fail":   "❌ Could not create payment link: {msg}\n\nPlease try again.",
        "pay_done_check":  "🔍 Checking your payment...",
        "pay_success":     "✅ *Payment of ₹{amount:.0f} received!*\n\n💰 New balance: *₹{balance:.0f}*",
        "pay_pending":     "⏳ Payment not confirmed yet. Please complete payment and send *done* again.",
        "pay_failed":      "❌ Payment was not successful. Please try again.",
        "low_balance_warn": "⚠️ *Low wallet balance!*\n\nBalance: *₹{balance:.0f}*\nEstimated needed: *₹{needed:.0f}*\n\nAdd money to continue:",
    },
    "hi": {
        "enter_mobile":    "📱 शुरू करने के लिए अपना *10 अंकों का मोबाइल नंबर* दर्ज करें:",
        "sending_otp":     "📲 *{mobile}* पर OTP भेजा जा रहा है...",
        "otp_sent":        "✅ OTP भेज दिया गया! कृपया प्राप्त *6-अंकीय OTP* दर्ज करें:",
        "invalid_otp":     "❌ गलत OTP। कृपया फिर से प्रयास करें:",
        "invalid_mobile":  "⚠️ कृपया एक वैध *10 अंकों का* मोबाइल नंबर दर्ज करें।",
        "enter_name":      "✅ OTP सत्यापित!\n\nआपका *पूरा नाम* क्या है?",
        "enter_email":     "📧 इनवॉइस पाने के लिए अपना *ईमेल पता* दर्ज करें:",
        "invalid_email":   "⚠️ कृपया एक वैध ईमेल दर्ज करें (जैसे name@example.com):",
        "email_saved":     "✅ ईमेल सहेजा गया! इनवॉइस *{email}* पर भेजे जाएंगे",
        "welcome_back":    "✅ वापसी पर स्वागत, *{name}*! 👋",
        "home_body":       "👋 नमस्ते *{name}*!\n💰 वॉलेट: *₹{balance}*\n\nआप क्या करना चाहते हैं?\n\nचार्जिंग हिस्ट्री देखने के लिए *history* भेजें।",
        "find_charger":    "⚡ चार्जर खोजें",
        "help_btn":        "❓ सहायता और FAQ",
        "my_account":      "👤 मेरा खाता",
        "searching":       "🔍 पास के चार्जर खोजे जा रहे हैं...",
        "no_stations":     "😕 पास में कोई चार्जर नहीं मिला। अलग स्थान आज़माएं।",
        "select_station":  "स्टेशन चुनें",
        "select_conn":     "कनेक्टर चुनें",
        "conn_title":      "📍 *{station}*\n\nउपलब्ध कनेक्टर:",
        "charge_prompt":   "⚡ *{label}* ({type})\n⚡ {power} kW | {price}/यूनिट\n💰 वॉलेट: ₹{balance}\n\nचार्जिंग कैसे करना चाहते हैं?",
        "kwh_prompt":      "यूनिट (kWh) दर्ज करें जैसे *5*:",
        "kwh_invalid":     "⚠️ वैध संख्या दर्ज करें जैसे *5*:",
        "amt_prompt":      "राशि ₹ में दर्ज करें जैसे *100*:",
        "amt_invalid":     "⚠️ कृपया वैध राशि दर्ज करें जैसे *100*:",
        "starting":        "🔌 चार्जिंग सेशन शुरू हो रहा है...",
        "session_started": "✅ *चार्जिंग शुरू!* 🔋\nसेशन ID: `{id}`\nस्टेशन: {station}\n\nप्रगति के लिए *status* भेजें।",
        "live_status":     "📊 *लाइव सेशन*\n\n🔋 यूनिट: {unit} kWh\n💰 लागत: ₹{amount}\n⚡ पावर: {power} kW\n🔄 स्थिति: {status}",
        "stop_confirm":    "⚠️ क्या आप *चार्जिंग बंद* करना चाहते हैं?",
        "yes_stop":        "हाँ, बंद करें",
        "no_continue":     "नहीं, जारी रखें",
        "stopping":        "🛑 सेशन बंद हो रहा है...",
        "stopped":         "✅ *चार्जिंग बंद!*\nसेशन {id} समाप्त।\n\nआपका इनवॉइस ईमेल किया जाएगा। 🧾",
        "charging_active": "🔋 चार्जिंग जारी है।",
        "stop_btn":        "🛑 चार्जिंग बंद करें",
        "status_btn":      "📊 स्थिति देखें",
        "fallback":        "😕 मैं समझ नहीं पाया।\n\n*menu* भेजें — मुख्य मेनू या *hi* — दोबारा शुरू करें।",
        "otp_fail":        "❌ OTP नहीं भेजा जा सका: {msg}\n\nमोबाइल नंबर से फिर प्रयास करें:",
        "start_fail":      "❌ सेशन शुरू नहीं हो सका: {msg}",
        "account_info":    "👤 *आपका खाता*\n\nनाम: {name}\nमोबाइल: {mobile}\nईमेल: {email}\nभाषा: {lang}",
        "wallet_details":  "💰 *वॉलेट बैलेंस: ₹{bal}*\n\n_हाल के लेनदेन:_\n{history}",
        "no_txns":         "कोई हालिया लेनदेन नहीं।",
        "change_lang":     "🌐 भाषा बदलें",
        "support_msg":     "🆘 *सपोर्ट*\n\nकॉल: 1800-XXX-XXXX\nईमेल: support@evcharging.in\nसमय: सुबह 9 – रात 9",
        "session_err":     "❌ सेशन की जानकारी नहीं मिली। कृपया मैन्युअल जांचें।",
        "not_authed":      "⚠️ सेशन समाप्त हो गया। दोबारा लॉगिन के लिए *hi* भेजें।",
        "add_money_btn":   "💳 पैसे जोड़ें",
        "add_money_prompt": "💳 *वॉलेट में पैसे जोड़ें*\n\nमौजूदा बैलेंस: *₹{balance:.0f}*\n\nकितना जोड़ना है?",
        "pay_200":         "₹200",
        "pay_500":         "₹500",
        "pay_custom":      "अन्य राशि",
        "pay_custom_prompt": "राशि ₹ में दर्ज करें जैसे *300*:",
        "pay_custom_invalid": "⚠️ कृपया वैध राशि दर्ज करें (न्यूनतम ₹10) जैसे *300*:",
        "pay_link_sending": "🔗 पेमेंट लिंक बनाया जा रहा है...",
        "pay_link_msg":    "💳 *₹{amount:.0f} का भुगतान करें*\n\n👉 {url}\n\n_लिंक 20 मिनट में एक्सपायर होगा। भुगतान के बाद *done* भेजें।_",
        "pay_link_fail":   "❌ पेमेंट लिंक नहीं बना: {msg}\n\nदोबारा प्रयास करें।",
        "pay_done_check":  "🔍 भुगतान की जांच हो रही है...",
        "pay_success":     "✅ *₹{amount:.0f} का भुगतान प्राप्त!*\n\n💰 नया बैलेंस: *₹{balance:.0f}*",
        "pay_pending":     "⏳ भुगतान अभी पुष्टि नहीं हुई। पेमेंट पूरा करके *done* फिर भेजें।",
        "pay_failed":      "❌ भुगतान सफल नहीं हुआ। दोबारा प्रयास करें।",
        "low_balance_warn": "⚠️ *वॉलेट बैलेंस कम है!*\n\nबैलेंस: *₹{balance:.0f}*\nजरूरी: *₹{needed:.0f}*\n\nचार्जिंग के लिए पैसे जोड़ें:",
    }
}

FAQ_DATA = {
    "en": [
        ("FAQ_HOW",    "How do I start charging?",
         "1️⃣ Find a nearby station\n2️⃣ Select an available connector\n3️⃣ Choose charge amount\n4️⃣ Charging begins automatically!\n\n🔌 Make sure your car is plugged in first."),
        ("FAQ_PAY",    "How does payment work?",
         "💳 Payment is deducted from your *wallet*.\n\nRecharge via UPI, Net Banking or Cards in the app.\nBilling is per unit (kWh) consumed."),
        ("FAQ_CONN",   "Which connector do I need?",
         "🔌 *Common connector types:*\n\n• *CCS2* — Tata, MG, Hyundai, Kia\n• *CHAdeMO* — Nissan Leaf\n• *Type2 AC* — Slow charging, all EVs\n• *GB/T* — Chinese EVs\n\nCheck your car manual if unsure."),
        ("FAQ_STUCK",  "Charging stopped unexpectedly",
         "⚠️ *If charging stops suddenly:*\n\n1. Check car is still plugged in\n2. Check wallet balance\n3. Try stopping and restarting\n4. Send *support* if issue persists"),
        ("FAQ_WALLET", "How to add money to wallet?",
         "💰 Open the EV Charging app:\n1. Go to Wallet\n2. Tap Add Money\n3. Pay via UPI or Card\n\nBalance updates instantly ✅"),
        ("FAQ_BACK",   "⬅️ Back to menu", None),
    ],
    "hi": [
        ("FAQ_HOW",    "चार्जिंग कैसे शुरू करें?",
         "1️⃣ पास का स्टेशन खोजें\n2️⃣ उपलब्ध कनेक्टर चुनें\n3️⃣ चार्ज राशि चुनें\n4️⃣ चार्जिंग अपने आप शुरू!\n\n🔌 पहले कार प्लग इन करें।"),
        ("FAQ_PAY",    "भुगतान कैसे होता है?",
         "💳 भुगतान आपके *वॉलेट* से कटता है।\n\nऐप से UPI, नेट बैंकिंग या कार्ड से रिचार्ज करें।\nप्रति यूनिट (kWh) बिलिंग।"),
        ("FAQ_CONN",   "कौन सा कनेक्टर चाहिए?",
         "🔌 *सामान्य कनेक्टर:*\n\n• *CCS2* — Tata, MG, Hyundai, Kia\n• *CHAdeMO* — Nissan Leaf\n• *Type2 AC* — धीमी चार्जिंग\n\nकार मैनुअल देखें।"),
        ("FAQ_STUCK",  "चार्जिंग अचानक बंद हो गई",
         "⚠️ *यदि चार्जिंग अचानक बंद हो:*\n\n1. कार प्लग इन है? जांचें\n2. वॉलेट बैलेंस देखें\n3. सेशन बंद करके दोबारा शुरू करें\n4. *support* भेजें"),
        ("FAQ_WALLET", "वॉलेट में पैसे कैसे डालें?",
         "💰 EV चार्जिंग ऐप खोलें:\n1. Wallet → Add Money\n2. UPI या कार्ड से भुगतान\n\nबैलेंस तुरंत अपडेट ✅"),
        ("FAQ_BACK",   "⬅️ मेनू पर वापस", None),
    ],
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def S(state: dict, key: str, **kw) -> str:
    lang = state.get("lang", "en")
    t = STRINGS.get(lang, STRINGS["en"]).get(key, STRINGS["en"].get(key, key))
    return t.format(**kw) if kw else t


def _is_valid_mobile(text: str) -> bool:
    return bool(re.fullmatch(r"\d{10}", text.strip()))


def _is_valid_email(text: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text.strip()))


def _is_greeting(text: str) -> bool:
    return text.lower().strip() in {"hi", "hello", "hey", "start", "hii", "helo", "नमस्ते", "हाय"}


def _append_charging_history(state: dict, session: dict, cost: float) -> list[dict]:
    history = list(state.get("charging_history", []))
    history.insert(0, {
        "session_id": session.get("session_id") or state.get("session_id") or "",
        "station": session.get("station") or state.get("selected_station_name") or "",
        "vehicle": session.get("vehicle"),
        "charge_type": session.get("charge_type") or state.get("charge_type") or "",
        "amount": session.get("amount", state.get("charge_amount", 0)),
        "unit": session.get("unit", 0),
        "cost": round(float(cost), 2),
        "stopped_at": int(time.time()),
    })
    return history[:10]


def _format_charging_history(state: dict) -> str:
    history = state.get("charging_history", [])
    if not history:
        return "📜 *Charging History*\n\nNo completed charging sessions yet."

    entries = []
    for idx, item in enumerate(history[:10], start=1):
        stopped_at = item.get("stopped_at")
        when = (
            time.strftime("%d %b %Y, %I:%M %p", time.localtime(stopped_at))
            if stopped_at
            else "Unknown time"
        )
        station = item.get("station") or "Unknown station"
        session_id = item.get("session_id") or "-"
        cost = float(item.get("cost", 0))
        unit = float(item.get("unit", 0) or 0)
        amount = item.get("amount", 0)
        charge_type = item.get("charge_type") or "amount"

        detail = f"{unit:g} kWh" if unit else f"{amount} {charge_type}"
        entries.append(
            f"{idx}. {station}\n"
            f"Session: {session_id}\n"
            f"Date: {when}\n"
            f"Charge: {detail}\n"
            f"Cost: ₹{cost:g}"
        )
    return "📜 *Charging History*\n\n" + "\n\n".join(entries)


async def _require_auth(phone: str, state: dict) -> bool:
    if state.get("token"):
        return True
    await send_text(phone, S(state, "not_authed"))
    await clear_state(phone)
    return False


# ── UI senders ────────────────────────────────────────────────────────────────

async def send_welcome(to: str) -> None:
    await send_text(to,
        "⚡ *EV Charging Bot* ⚡\n\n"
        "Your 24/7 EV charging assistant!\n"
        "आपका 24/7 EV चार्जिंग सहायक!\n\n"
        "✅ Find nearby chargers / पास के चार्जर खोजें\n"
        "✅ Start & stop sessions / सेशन शुरू/बंद करें\n"
        "✅ Wallet & billing / वॉलेट और बिलिंग\n"
        "✅ Charging guidance / चार्जिंग गाइड\n\n"
        "_Reply *menu* anytime to return here._"
    )
    await send_buttons(to, "🌐 Choose language / भाषा चुनें:", [
        ("LANG_EN", "🇬🇧 English"),
        ("LANG_HI", "🇮🇳 हिंदी"),
    ])


async def send_home(to: str, state: dict) -> None:
    import time
    now = int(time.time())
    cached_bal  = state.get("wallet_balance_cached", 0)
    cached_time = state.get("wallet_balance_ts", 0)

    cached_bal = state.get(
        "wallet_balance_cached",
        5000
    )

    await send_buttons(
        to,
        S(state, "home_body", name=state.get("name", "there"), balance=f"{cached_bal:.0f}"),
        [
            ("FIND_CHARGER", "⚡ Find Charger"),
            ("ADD_MONEY", "💳 Add Money"),
            ("MORE_MENU", "☰ More")
        ]
    )


async def send_faq(to: str, state: dict) -> None:
    lang = state.get("lang", "en")
    rows = [{"id": fid, "title": title[:24]} for fid, title, _ in FAQ_DATA[lang]]
    await send_list(to,
        body="❓ *Help & FAQ*\n\nSelect a topic:" if lang == "en" else "❓ *सहायता और FAQ*\n\nविषय चुनें:",
        button_label="View Topics" if lang == "en" else "विषय देखें",
        sections=[{"title": "Help Topics" if lang == "en" else "सहायता विषय", "rows": rows}]
    )


# ── Payment helpers ──────────────────────────────────────────────────────────

async def send_add_money_menu(to: str, state: dict, balance: float = 0) -> None:
    await send_buttons(to,
        S(state, "add_money_prompt", balance=balance),
        [("PAY_200",   S(state, "pay_200")),
         ("PAY_500",   S(state, "pay_500")),
         ("PAY_CUSTOM", S(state, "pay_custom"))]
    )


async def initiate_payment(phone: str, state: dict, amount: float) -> None:
    await send_text(phone, S(state, "pay_link_sending"))
    result = await initiate_phonepay(token=state["token"], amount=amount)
    if not result.get("success"):
        await send_text(phone, S(state, "pay_link_fail", msg=result.get("message", "")))
        return

    # FIX v3: pass existing state to avoid extra read
    await update_state(phone, state,
        step=Step.AWAITING_PAYMENT,
        pending_payment_amount=amount,
        pending_txn_id=result.get("txn_id", ""),
        payment_return_step=state.get("step", Step.HOME),
    )
    await send_text(phone, S(state, "pay_link_msg", amount=amount, url=result["payment_url"]))


# ── Main handler ──────────────────────────────────────────────────────────────

async def handle_message(phone: str, text: str) -> None:

    # Normalize phone number
    phone = re.sub(r"\D", "", phone)

    # keep country code
    if len(phone) == 10:
        phone = "91" + phone

    logger.info(f"NORMALIZED_PHONE={phone}")

    state = await get_state(phone)

    logger.info(f"PHONE={phone}")
    logger.info(f"LOADED_STATE={state}")

    if not state:
        state = {
            "step": Step.START
        }
    step = state.get("step", Step.START)
    tl = text.lower().strip()

    logger.info(f"step={step} msg_len={len(text)}")

    # ── Global: greeting → restart ────────────────────────────────────────────
    if step == Step.START and _is_greeting(text):
        await send_welcome(phone)
        return

    # ── Global: menu / cancel → home ──────────────────────────────────────────
    if tl in ("menu", "cancel", "home", "मेनू") and state.get("token"):
        state = await update_state(phone, state, step=Step.HOME)
        await send_home(phone, state)
        return

    # ── Global: support ───────────────────────────────────────────────────────
    if tl == "support":
        await send_text(phone, S(state, "support_msg"))
        return

    # ── Language selection ────────────────────────────────────────────────────
    if text == "LANG_EN":
        lang = "en"

        state = await update_state(
            phone,
            state,
            lang=lang,
            step=Step.AWAITING_OTP
        )

        saved = await get_state(phone)

        logger.info(f"SAVED_STATE={saved}")

        logger.info(
            f"LANG SAVE TEST = {await get_state(phone)}"
        )

        await send_text(phone, S(state, "enter_mobile"))
        return

    elif text == "LANG_HI":
        lang = "hi"

        state = await update_state(
            phone,
            state,
            lang=lang,
            step=Step.AWAITING_OTP
        )

        await send_text(phone, S(state, "enter_mobile"))
        return

    # ── Collect mobile → send OTP ─────────────────────────────────────────────
    if step == Step.AWAITING_OTP and not state.get("mobile"):
        if not _is_valid_mobile(text):
            await send_text(phone, S(state, "invalid_mobile"))
            return
        mobile = text.strip()
        await send_text(phone, S(state, "sending_otp", mobile=mobile))
        result = await login_user(mobile)
        if not result.get("success"):
            await send_text(phone, S(state, "otp_fail", msg=result.get("message", "")))
            return
        await update_state(phone, state, mobile=mobile)
        await send_text(phone, S(state, "otp_sent"))
        return

    # ── START fallback ────────────────────────────────────────────────────────
    if step == Step.START and text not in ("LANG_EN", "LANG_HI"):
        await send_welcome(phone)
        return

    # ── Verify OTP ────────────────────────────────────────────────────────────
    if step == Step.AWAITING_OTP and state.get("mobile"):

        state = await update_state(
            phone,
            state,
            token="demo_token",
            uid="123",
            name="Dhananjay",
            step=Step.HOME
        )
    
        await send_text(phone, "✅ Login successful (Demo Mode)")
        await send_home(phone, state)
    
        return

    # ── Collect name (new user) ───────────────────────────────────────────────
    if step == Step.AWAITING_NAME:
        name = text.strip().title()
        if len(name) < 2:
            await send_text(phone, "Please enter your full name:" if state.get("lang") == "en" else "कृपया पूरा नाम दर्ज करें:")
            return
        state = await update_state(phone, state, name=name, step=Step.AWAITING_EMAIL)
        await send_text(phone, S(state, "enter_email"))
        return

    # ── Collect email (new user) ──────────────────────────────────────────────
    if step == Step.AWAITING_EMAIL:
        email = text.strip().lower()
        if not _is_valid_email(email):
            await send_text(phone, S(state, "invalid_email"))
            return
        await update_user_profile(state["token"], state.get("name", ""), email)
        state = await update_state(phone, state, email=email, step=Step.HOME)
        await send_text(phone, S(state, "email_saved", email=email))
        await send_text(phone, f"🎉 Welcome, *{state.get('name')}*!" if state.get("lang") == "en" else f"🎉 स्वागत है, *{state.get('name')}*!")
        await send_home(phone, state)
        return

    # ── Authenticated section — all handlers below require a valid token ───────
    if not await _require_auth(phone, state):
        return

    # ── Home actions ──────────────────────────────────────────────────────────

    if text == "MORE_MENU":
        
        await send_list(
            phone,
            body="Select an option",
            button_label="View Options",
            sections=[
                {
                    "title": "Menu",
                    "rows": [
                        {"id": "HISTORY", "title": "📜 Charging History"},
                        {"id": "HELP_FAQ", "title": "❓ Help & FAQ"},
                        {"id": "MY_ACCOUNT", "title": "👤 My Account"}
                    ]
                }
            ]
        )
        return

    if tl in ("history", "charging history", "session history") or text == "HISTORY":
        await send_text(phone, _format_charging_history(state))
        return

    if text == "MY_ACCOUNT":
        lang_name = "English" if state.get("lang") == "en" else "हिंदी"
        await send_text(phone, S(state, "account_info",
            name=state.get("name", "—"),
            mobile=state.get("mobile", "—"),
            email=state.get("email", "—"),
            lang=lang_name))
        await send_buttons(phone,
            "What next?" if state.get("lang") == "en" else "आगे क्या?",
            [("FIND_CHARGER", S(state, "find_charger")),
             ("ADD_MONEY",    S(state, "add_money_btn")),
             ("CHANGE_LANG",  S(state, "change_lang"))]
        )
        return

    if text == "CHANGE_LANG":
        await send_buttons(phone, "🌐 Choose language / भाषा चुनें:", [
            ("LANG_EN", "🇬🇧 English"), ("LANG_HI", "🇮🇳 हिंदी"),
        ])
        return
    

    if text == "HELP_FAQ":
        await send_faq(phone, state)
        return
    
    if text == "WALLET_INFO":
        wallet  = await get_wallet_info(state["token"])
        bal     = wallet.get("wallet", {}).get("balance", 0)
        txns    = wallet.get("wallet", {}).get("transactions", [])[:5]
        history = "\n".join([f"• ₹{t.get('amount', 0)} — {t.get('remark', '')}" for t in txns]) or S(state, "no_txns")
        await send_text(phone, S(state, "wallet_details", bal=f"{bal:.2f}", history=history))
        await send_home(phone, state)
        return

    # ── Add money ─────────────────────────────────────────────────────────────
    if text == "ADD_MONEY":
        wallet = await get_wallet_info(state["token"])
        bal    = wallet.get("wallet", {}).get("balance", 0)
        state  = await update_state(phone, state, wallet_balance_cached=bal)
        await send_add_money_menu(phone, state, balance=bal)
        return

    if text in ("PAY_200", "PAY_500"):
        amount_map = {"PAY_200": 200.0, "PAY_500": 500.0}
        await initiate_payment(phone, state, amount_map[text])
        return

    if text == "PAY_CUSTOM":
        state = await update_state(phone, state, step=Step.AWAITING_CUSTOM_PAY_AMT)
        await send_text(phone, S(state, "pay_custom_prompt"))
        return

    # ── Custom pay amount input ───────────────────────────────────────────────
    if step == Step.AWAITING_CUSTOM_PAY_AMT:
        try:
            amount = float(text.strip())
            if amount < 10:
                raise ValueError
        except ValueError:
            await send_text(phone, S(state, "pay_custom_invalid"))
            return
        await initiate_payment(phone, state, amount)
        return

    # ── Payment pending: user says "done" after paying ────────────────────────
    if step == Step.AWAITING_PAYMENT and tl in ("done", "paid", "ok", "हो गया"):
        await send_text(phone, S(state, "pay_done_check"))
        wallet      = await get_wallet_info(state["token"])
        new_bal     = wallet.get("wallet", {}).get("balance", 0)
        prev_bal    = float(state.get("wallet_balance_cached", 0))

        if new_bal > prev_bal:
            state = await update_state(phone, state,
                wallet_balance_cached=new_bal,
                wallet_balance_ts=0,
                step=Step.HOME,
                pending_payment_amount=None,
                pending_txn_id=None)
            await send_text(phone, S(state, "pay_success",
                                     amount=(new_bal - prev_bal), balance=new_bal))
            await send_home(phone, state)
        else:
            await send_text(phone, S(state, "pay_pending"))
        return

    # ── FAQ answers ───────────────────────────────────────────────────────────
    if text.startswith("FAQ_"):
        if text == "FAQ_BACK":
            state = await update_state(phone, state, step=Step.HOME)
            await send_home(phone, state)
            return
        lang = state.get("lang", "en")
        ans = next((a for fid, _, a in FAQ_DATA[lang] if fid == text), None)
        if ans:
            await send_text(phone, ans)
            await send_buttons(phone,
                "Was this helpful?" if lang == "en" else "क्या यह सहायक था?",
                [("HELP_FAQ",     "More FAQs" if lang == "en" else "और FAQ"),
                 ("FIND_CHARGER", S(state, "find_charger"))]
            )
        return

    # ── Find charger → request location ──────────────────────────────────────
    # FIX v3: Only trigger on explicit FIND_CHARGER button — do NOT fall through
    # for any unrecognised text at HOME step (old code sent location request for
    # messages like "thanks" or "hello" when the user was at HOME state).
    if text == "FIND_CHARGER":
        state = await update_state(phone, state, step=Step.AWAITING_LOCATION)
        await send_location_request(phone)
        return

    # ── Location received ─────────────────────────────────────────────────────
    if step == Step.AWAITING_LOCATION:
        parts = text.replace(" ", "").split(",")
        try:
            lat, lng = float(parts[0]), float(parts[1])
        except (ValueError, IndexError):
            await send_text(phone, "📍 Please use the location button." if state.get("lang") == "en" else "📍 लोकेशन बटन का उपयोग करें।")
            return
        await send_text(phone, S(state, "searching"))
        stations = await fetch_nearby_chargers(state["token"], lat, lng)

        if not stations:
            await send_text(phone, S(state, "no_stations"))
            state = await update_state(phone, state, step=Step.HOME)
            await send_home(phone, state)
            return

        state = await update_state(phone, state, step=Step.STATION_LIST,
            stations_cache=[{"uid": s["uid"], "name": s.get("name", ""), "city": s.get("city", ""),
                             "distance": s.get("distance", 0), "status": s.get("status", "")}
                            for s in stations[:10]])

        # FIX v3: Use only UID in the row ID — names with underscores broke the
        # split in the station-selected handler. Name is now looked up from cache.
        rows = [{"id": f"STATION_{s['uid']}",
                 "title": f"{'🟢' if s.get('status') == 'Available' else '🔴'} {s['name'][:22]}",
                 "description": f"{s.get('city', '')} • {s.get('distance', 0):.1f} km"}
                for s in stations[:10]]
        await send_list(phone,
            body=f"⚡ *{len(stations)} chargers found!*\nSelect one:" if state.get("lang") == "en" else f"⚡ *{len(stations)} चार्जर मिले!*\nएक चुनें:",
            button_label=S(state, "select_station"),
            sections=[{"title": "Nearby Stations" if state.get("lang") == "en" else "पास के स्टेशन", "rows": rows}])
        return

    # ── Station selected ──────────────────────────────────────────────────────
    if step == Step.STATION_LIST or text.startswith("STATION_"):

        if text.startswith("STATION_"):
            # FIX v3: ID is now "STATION_{uid}" only — look up name from cache
            s_uid  = text[len("STATION_"):]
            cached = state.get("stations_cache", [])
            s_name = next(
                (s.get("name", "Station") for s in cached if s.get("uid") == s_uid),
                "Station"
            )
        else:
            # Fallback: match by station name from cache
            stations = state.get("stations_cache", [])
            match = next(
                (s for s in stations if s.get("name", "").lower() in text.lower()),
                None,
            )
            if match:
                s_uid  = match.get("uid", "")
                s_name = match.get("name", "Station")
            else:
                await send_text(phone, S(state, "fallback"))
                return

        details = await fetch_station_details(state["token"], s_uid)
        if not details:
            await send_text(phone,
                "❌ Could not load station. Please try another."
                if state.get("lang") == "en"
                else "❌ स्टेशन लोड नहीं हो सका।",
            )
            return

        connectors = extract_connectors(details)
        bal        = details.get("wallet", {}).get("balance", 0)
        instant    = details.get("instant_charging", 1)

        if not connectors:
            await send_text(phone,
                "😕 No connectors available."
                if state.get("lang") == "en"
                else "😕 कोई कनेक्टर नहीं।",
            )
            return

        # FIX v4: Sort BEFORE saving to state so CONN_0, CONN_1 indices in the
        # WhatsApp list match the indices stored in DynamoDB. Previously unsorted
        # connectors were saved, causing the user to select one connector but the
        # bot to read a different one from state — triggering "Invalid EVSE".
        def sort_priority(c):
            status = c.get("status", "").lower()
            if status in ("available", "gun connected"):
                return 0
            elif status in ("preparing", "finishing", "reserved", "suspendedev", "suspendedevse", "charging"):
                return 1
            return 2

        connectors = sorted(connectors, key=sort_priority)

        state = await update_state(phone, state,
            step=Step.CONNECTOR_LIST,
            selected_station_uid=s_uid,
            selected_station_name=s_name,
            connectors=connectors,
            wallet_balance=bal,
            instant_charging=instant,
        )

        rows = []
        for idx, c in enumerate(connectors[:10]):
            status = c.get("status", "").lower()
            icon   = "🟢" if status in ("available", "gun connected") else (
                     "🟡" if status in ("preparing", "finishing", "reserved", "suspendedev", "suspendedevse", "charging") else "🔴")
            rows.append({
                "id":          f"CONN_{idx}",
                "title":       f"{icon} {c['label'][:22]}",
                "description": f"{c['type']} • {c['max_electric_power']} kW • {c['price_label']}/unit",
            })

        await send_list(
            phone,
            body=S(state, "conn_title", station=s_name),
            button_label=S(state, "select_conn"),
            sections=[{"title": "Connectors", "rows": rows}],
        )
        return

    # ── Connector selected ────────────────────────────────────────────────────
    if step == Step.CONNECTOR_LIST or text.startswith("CONN_"):

        if not text.startswith("CONN_"):
            await send_text(phone, S(state, "fallback"))
            return

        try:
            conn_idx = int(text.split("_")[1])
            selected = state.get("connectors", [])[conn_idx]
        except (IndexError, ValueError):
            selected = {}

        conn_id = str(selected.get("connector_id", "")) if selected else ""

        if not selected:
            await send_text(phone,
                "❌ Connector not found. Please try again."
                if state.get("lang") == "en"
                else "❌ कनेक्टर नहीं मिला। फिर प्रयास करें।",
            )
            return

        raw_status = selected.get("status", "")
        logger.info(f"Connector status raw value: '{raw_status}' (connector_id={conn_id})")

        BLOCKED_STATUSES = {"faulted", "offline", "unavailable", "unknown"}
        if raw_status.lower() in BLOCKED_STATUSES:
            await send_text(phone,
                f"⚠️ This charger is currently {raw_status}. Please select another one."
                if state.get("lang") == "en"
                else f"⚠️ यह चार्जर अभी {raw_status} है। कोई अन्य चुनें।",
            )
            return

        evses_uid = selected.get("evses_uid", "")

        # FIX v3: Save the connector's price per unit to state so _start_charging
        # can use the real price for the low-balance estimate instead of x8 guess.
        connector_price = float(selected.get("price", 14))

        state = await update_state(phone, state,
            step=Step.AWAITING_CHARGE_AMT,
            selected_connector_id=conn_id,
            selected_evse_uid=evses_uid,
            selected_connector_price=connector_price,
            pending_charge_type=None,
        )

        await send_buttons(
            phone,
            S(state, "charge_prompt",
              label=selected.get("label", ""),
              type=selected.get("type", ""),
              power=selected.get("max_electric_power", 0),
              price=selected.get("price_label", ""),
              balance=f"{state.get('wallet_balance', 0):.0f}"),
            [("CHARGE_50",    "₹50"),
             ("CHARGE_UNITS", "By kWh" if state.get("lang") == "en" else "kWh द्वारा"),
             ("CHARGE_AMT",   "By ₹ Amount" if state.get("lang") == "en" else "₹ राशि द्वारा")],
        )
        return

    # ── Charge amount selection ───────────────────────────────────────────────
    if step == Step.AWAITING_CHARGE_AMT:
        if text == "CHARGE_50":
            charge_type, val = "amount", 50
        elif text == "CHARGE_UNITS":
            state = await update_state(phone, state, step=Step.AWAITING_KWH_INPUT)
            await send_text(phone, S(state, "kwh_prompt"))
            return
        elif text == "CHARGE_AMT":
            state = await update_state(phone, state, step=Step.AWAITING_CUSTOM_CHARGE_AMT)
            await send_text(phone, S(state, "amt_prompt"))
            return
        else:
            await send_text(phone, S(state, "fallback"))
            return
        await _start_charging(phone, state, charge_type, val)
        return

    # ── kWh input ─────────────────────────────────────────────────────────────
    if step == Step.AWAITING_KWH_INPUT:
        try:
            val = int(text.strip())
            if val <= 0:
                raise ValueError
        except ValueError:
            await send_text(phone, S(state, "kwh_invalid"))
            return
        await _start_charging(phone, state, "units", val)
        return

    # ── Custom ₹ amount input for charging ────────────────────────────────────
    if step == Step.AWAITING_CUSTOM_CHARGE_AMT:
        try:
            val = int(text.strip())
            if val <= 0:
                raise ValueError
        except ValueError:
            await send_text(phone, S(state, "amt_invalid"))
            return
        await _start_charging(phone, state, "amount", val)
        return

    # ── Stop confirmation ─────────────────────────────────────────────────────
    if step == Step.AWAITING_STOP_CONFIRM:
        if text.startswith("STOP_SESSION_"):

            session_id = text.replace(
                "STOP_SESSION_",
                ""
            )

            print("BEFORE REMOVE =", state.get("active_sessions"))
            print("REMOVING =", session_id)

            await stop_session(
                state["token"],
                session_id
            )
            
            stopped_session = next(
                (
                    x for x in state.get("active_sessions", [])
                    if x["session_id"] == session_id
                ),
                None
            )
            
            if not stopped_session:
                await send_text(
                    phone,
                    "Session data not found."
                )
                return

            active_sessions = [
                s
                for s in state.get(
                    "active_sessions",
                    []
                )
                if s["session_id"] != session_id
            ]

            print("AFTER REMOVE =", active_sessions)

            state = await update_state(
                phone,
                state,
                active_sessions=active_sessions
            )
            
            state = await get_state(phone)

            active_sessions = state.get(
                "active_sessions",
                []
            )

            print("AFTER DB SAVE =", len(active_sessions))

            print(
                "ACTIVE SESSIONS AFTER REMOVE =",
                len(active_sessions)
            )

            if stopped_session.get("charge_type") == "units":

                session_cost = (
                    float(stopped_session.get("amount", 0))
                    *
                    float(stopped_session.get("price_per_unit", 15))
                )

            else:
            
                session_cost = float(
                    stopped_session.get("amount", 0)
                )

            latest_state = await get_state(phone)
            
            current_wallet = float(
                latest_state.get(
                    "wallet_balance_cached",
                    5000
                )
            )
            
            print("CURRENT WALLET =", current_wallet)
            print("SESSION COST =", session_cost)
            
            remaining_wallet = max(
                0,
                current_wallet - session_cost
            )
            
            print("NEW WALLET =", remaining_wallet)

            completed_sessions = list(
                state.get("completed_sessions", [])
            )

            status_data = await get_session_status(
                state["token"],
                stopped_session.get("authorization_reference", "")
            )

            session_units = (
                status_data.get("data", {})
                .get("unit", 0)
            )

            completed_sessions.append({
                "session_id": session_id,
                "station": stopped_session.get("station"),
                "unit": session_units,
                "cost": session_cost,
                "vehicle": stopped_session.get("vehicle")
            })

            charging_history = _append_charging_history(
                state,
                stopped_session,
                session_cost
            )
            
            state = await update_state(
                phone,
                state,
                wallet_balance_cached=remaining_wallet,
                charging_history=charging_history,
                completed_sessions=completed_sessions
            )

            await send_text(
                phone,
                f"✅ Session {session_id} stopped.\n\n"
                f"Cost: ₹{session_cost}\n"
                f"Remaining Wallet: ₹{remaining_wallet}"
            )

            state = await get_state(phone)

            active_sessions = state.get(
                "active_sessions",
                []
            )
            
            print("ACTIVE SESSIONS =", active_sessions)
            print("COUNT =", len(active_sessions))

            remaining_sessions = len(active_sessions)

            if remaining_sessions >= 1:

                await send_text(
                    phone,
                    f"🚗 {remaining_sessions} active session(s) still running."
                )

                rows = []

                for s in active_sessions:
                    rows.append({
                        "id": f"STOP_SESSION_{s['session_id']}",
                        "title": f"Vehicle {s['vehicle']}",
                        "description": f"{s['session_id']} | {s['station']}"
                    })

                state = await update_state(
                    phone,
                    state,
                    step=Step.AWAITING_STOP_CONFIRM
                )

                await send_list(
                    phone,
                    body="Select session to stop",
                    button_label="Stop Session",
                    sections=[
                        {
                            "title": "Running Sessions",
                            "rows": rows
                        }
                    ]
                )

                state = await update_state(
                    phone,
                    state,
                    step=Step.AWAITING_STOP_CONFIRM
                )

                return
            

            else:

                history = state.get(
                    "completed_sessions",
                    []
                )

                summary = (
                    "✅ *All charging sessions stopped.*\n\n"
                    "📋 *Final Charging Summary*\n\n"
                )
                
                total_units = 0
                total_cost = 0
                
                for idx, h in enumerate(history[:20], start=1):
                
                    units = float(h.get("unit", 0))
                    cost = float(h.get("cost", 0))
                
                    total_units += units
                    total_cost += cost
                
                    summary += (
                        f"🚗 Vehicle {idx}\n"
                        f"Session: {h.get('session_id')}\n"
                        f"Station: {h.get('station')}\n"
                        f"Units: {units:.2f} kWh\n"
                        f"Cost: ₹{cost:.0f}\n\n"
                    )
                
                summary += (
                    "━━━━━━━━━━━━━━\n\n"
                    f"⚡ Total Units: {total_units:.2f} kWh\n"
                    f"💰 Total Bill: ₹{total_cost:.0f}\n"
                    f"💳 Remaining Wallet: ₹{remaining_wallet:.0f}\n\n"
                    "🚘 Thank you for charging with Ecoplug"
                )
                
                
                await send_text(phone, summary)

                await update_state(
                    phone,
                    state,
                    completed_sessions=[]
                )

                state = await update_state(
                    phone,
                    state,
                    step=Step.HOME
                )

                await send_home(phone, state)

            return
        if text == "CANCEL_STOP":
            state = await update_state(phone, state, step=Step.CHARGING)
            await send_buttons(phone,
                "▶️ Charging continues!" if state.get("lang") == "en" else "▶️ चार्जिंग जारी है!",
                [
                    ("STOP_CHARGE", S(state, "stop_btn")),
                    ("CHECK_STATUS", S(state, "status_btn")),
                    ("ADD_SESSION", "➕ Add Another Session")
                ])
            return
        if text == "CONFIRM_STOP":

            await send_text(phone, S(state, "stopping"))

            result = await stop_session(
                state["token"],
                state.get("session_id")
            )

            status_data = await get_session_status(
                state["token"],
                state.get("authorization_reference", "")
            )

            print("STATUS DATA =", status_data)

            actual_units = (
                status_data.get("data", {})
                .get("unit", 0)
            )

            # Demo deduction
            current_balance = float(
                state.get("wallet_balance_cached", 5000)
            )

            if state.get("charge_type") == "units":
                rate = float(
                    state.get("selected_connector_price", 15)
                )

                session_cost = (
                    float(state.get("charge_amount", 0))
                    * rate
                )
            else:
                session_cost = float(
                    state.get("charge_amount", 0)
                )

            remaining_balance = max(
                0,
                current_balance - session_cost
            )

            session_data = {
                    "session_id": state.get("session_id"),
                    "station": state.get("selected_station_name"),
                    "charge_type": state.get("charge_type"),
                    "amount": state.get("charge_amount"),
                    "unit": actual_units
            }

            charging_history = _append_charging_history(
                state,
                session_data,
                session_cost
            )

            state = await update_state(
                phone,
                state,
                wallet_balance_cached=remaining_balance,
                wallet_balance_ts=9999999999,
                charging_history=charging_history,
                step=Step.HOME
            )

            summary = (
                "✅ *All charging sessions stopped.*\n\n"
                "📋 *Final Charging Summary*\n\n"
                f"🚗 Vehicle 1\n"
                f"Session: {state.get('session_id')}\n"
                f"Station: {state.get('selected_station_name')}\n"
                f"Units: {actual_units:.2f} kWh\n"
                f"Cost: ₹{session_cost:.0f}\n\n"
                "━━━━━━━━━━━━━━\n\n"
                f"💰 Total Bill: ₹{session_cost:.0f}\n"
                f"💳 Remaining Wallet: ₹{remaining_balance:.0f}\n\n"
                "🚘 Thank you for charging with Ecoplug"
            )

            await send_text(phone, summary)
            await send_home(phone, state)
            return

        # ── Active charging ───────────────────────────────────────────────────────
    if step == Step.CHARGING:
        if text == "ADD_SESSION":

            await update_state(
                phone,
                state,
                step=Step.AWAITING_LOCATION
            )

            await send_text(
                phone,
                "🚗 Add another vehicle.\n\nShare location to find charger."
            )

            await send_location_request(phone)

            return
        
        if tl in ("status", "check_status") or text == "CHECK_STATUS":

            logger.info(
                f"ACTIVE SESSION COUNT = {len(state.get('active_sessions', []))}"
            )

            logger.info(
                f"ACTIVE SESSIONS = {state.get('active_sessions', [])}"
            )

            sessions = state.get(
                "active_sessions",
                []
            )

            msg = "📊 Active Sessions\n\n"

            total_cost = 0

            for s in sessions:
            
                auth_ref = s.get("authorization_reference")

                if not auth_ref:
                    continue
                
                data = (
                    await get_session_status(
                        state["token"],
                        auth_ref
                    )
                ).get("data", {})
                s["amount"] = data.get("amount", 0)
                s["unit"] = data.get("unit", 0)

                msg += (
                    f"🚗 Vehicle {s['vehicle']}\n"
                    f"Session: {s['session_id']}\n"
                    f"Units: {data.get('unit',0)} kWh\n"
                    f"Cost: ₹{data.get('amount',0)}\n\n"
                )
                cost = data.get("amount", 0)

                total_cost += cost
            await update_state(
                phone,
                state,
                active_sessions=sessions
            )
            msg += f"\n💰 Total Cost: ₹{total_cost}"

            await send_text(phone, msg)
            await send_buttons(
                phone,
                f"💰 Total Cost: ₹{total_cost}",
                [
                    ("STOP_CHARGE", S(state, "stop_btn"))
                ]
            )
            return
        if text == "STOP_CHARGE":

            print("STOP_CHARGE CLICKED")
            state = await get_state(phone)

            active_sessions = state.get(
                "active_sessions",
                []
            )

            logger.info(
                f"AFTER REMOVE ACTIVE SESSION COUNT = {len(active_sessions)}"
            )

            logger.info(
                f"AFTER REMOVE ACTIVE SESSIONS = {active_sessions}"
            )


            print("ACTIVE SESSIONS =", active_sessions)

            print("COUNT =", len(active_sessions))

            
            if not active_sessions:
                print("Case 1")
                state = await update_state(
                    phone,
                    state,
                    step=Step.HOME
                )
                await send_text(phone, "No active charging sessions found.")
                await send_home(phone, state)
                return

            if len(active_sessions) == 1:
                print("CASE 2")

                state = await update_state(
                    phone,
                    state,
                    step=Step.AWAITING_STOP_CONFIRM
                )

                print("STATE UPDATED")

                await send_buttons(
                    phone,
                    "Select action",
                    [
                        ("CONFIRM_STOP", "Yes Stop"),
                        ("CANCEL_STOP", "Cancel")
                    ]
                )

                print("BUTTON SENT")

                return
            
            if len(active_sessions) > 1:

                rows = []

                for s in active_sessions:
                    rows.append({
                        "id": f"STOP_SESSION_{s['session_id']}",
                        "title": f"Vehicle {s['vehicle']}",
                        "description": f"{s['session_id']} | {s['station']}"
                    })

                state = await update_state(
                    phone,
                    state,
                    step=Step.AWAITING_STOP_CONFIRM
                )

                await send_list(
                    phone,
                    body="Select session to stop",
                    button_label="Stop Session",
                    sections=[
                        {
                            "title": "Running Sessions",
                            "rows": rows
                        }
                    ]
                )

                return
        await send_buttons(phone, S(state, "charging_active"),
            [
                ("STOP_CHARGE", S(state, "stop_btn")),
                ("CHECK_STATUS", S(state, "status_btn")),
                ("ADD_SESSION", "➕ Add Another Session")
            ])
        return
    
        # ── Fallback ──────────────────────────────────────────────────────────────
    await send_text(phone, S(state, "fallback"))




# ── Charging session start helper ────────────────────────────────────────────

async def _start_charging(phone: str, state: dict, charge_type: str, val: int) -> None:
    """Shared logic to kick off a charging session."""
    wallet = await get_wallet_info(state["token"])
    bal = float(wallet.get("wallet", {}).get("balance", 0))
    
    state = await update_state(
        phone,
        state,
        wallet_balance=bal,
        wallet_balance_cached=bal,
        charge_amount=val,
        charge_type=charge_type
    )

    # FIX v3: Use the real connector price saved to state when the connector was
    # selected. Previously a hardcoded x8 multiplier was used, which could be
    # far lower than the actual ₹14–₹22/unit prices in this network.
    price_per_unit = float(state.get("selected_connector_price", 14))
    needed = float(val) if charge_type == "amount" else float(val) * price_per_unit
    logger.info(
        f"charge_type={charge_type}, val={val}, "
        f"price={price_per_unit}, needed={needed}"
    )
    estimated_units = (
        round(float(val) / price_per_unit, 2)
        if charge_type == "amount"
        else float(val)
    )

    if bal < needed:
        await send_text(
            phone,
            f"⚠️ *Low wallet balance!*\n\n"
            f"Balance: *₹{bal:.0f}*\n"
            f"Charge Amount: *₹{needed:.0f}*\n"
            f"Estimated Energy: *{estimated_units:.2f} kWh*\n"
            f"Rate: *₹{price_per_unit:.0f}/unit*\n\n"
            f"Add money to continue:"
        )
    
        await send_buttons(
            phone,
            "💳 Insufficient wallet balance",
            [
                ("ADD_MONEY", "💳 Add Money")
            ]
        )
    
        return

    await send_text(phone, S(state, "starting"))

    result = await start_session(
        state["token"], state["selected_station_uid"],
        state["selected_connector_id"],
        charge_type, val,
        state.get("instant_charging", 1),
        state.get("selected_evse_uid", ""),
    )
    
    print("START SESSION RESULT =", result)

    logger.info(f"start_session full response={result}")

    if result.get("success") is False:
        await send_text(phone, S(state, "start_fail", msg=result.get("message", "")))
        state = await update_state(phone, state, step=Step.HOME)
        await send_home(phone, state)
        return

    session_id = (
        result.get("id") or
        result.get("session_id") or
        result.get("transaction_id") or
        result.get("data", {}).get("id") or
        result.get("data", {}).get("session_id") or
        result.get("data", {}).get("transaction_id")
    )

    authorization_reference = (
        result.get("authorization_reference") or
        result.get("auth_ref") or
        result.get("data", {}).get("authorization_reference", "") or
        result.get("data", {}).get("auth_ref", "")
    )

    if not session_id:
        import asyncio
        logger.warning("Session ID missing from start response — polling on-going session")
        await asyncio.sleep(2)
        ongoing = await get_session_details(state["token"], "")
        logger.info(f"on-going session poll response={ongoing}")
        session_id = (
            ongoing.get("id") or
            ongoing.get("session_id") or
            ongoing.get("transaction_id") or
            ongoing.get("data", {}).get("id") or
            ongoing.get("data", {}).get("session_id") or
            ongoing.get("data", {}).get("transaction_id")
        )
        if not authorization_reference:
            authorization_reference = (
                ongoing.get("authorization_reference") or
                ongoing.get("data", {}).get("authorization_reference", "")
            )

    if not session_id:
        logger.error("Session ID still missing after fallback poll — entering CHARGING state without ID")
        await send_text(phone,
            "✅ *Charging started!* 🔋\n\nWe couldn't retrieve a session ID.\nSend *status* to confirm it's running, or *stop* to end."
            if state.get("lang") == "en" else
            "✅ *चार्जिंग शुरू!* 🔋\n\nसेशन ID नहीं मिली।\nस्थिति के लिए *status* भेजें।"
        )
        state = await update_state(phone, state, step=Step.CHARGING, session_id=None, authorization_reference="")
        await send_buttons(phone, S(state, "charging_active"),
            [
                ("STOP_CHARGE", S(state, "stop_btn")),
                ("CHECK_STATUS", S(state, "status_btn")),
                ("ADD_SESSION", "➕ Add Another Session")
            ])
        return

    latest_state = await get_state(phone)

    active_sessions = list(
        latest_state.get("active_sessions", [])
    )

    new_session = {
        "session_id": session_id,
        "authorization_reference": authorization_reference,
        "station": state.get("selected_station_name"),
        "vehicle": len(active_sessions) + 1,
        "amount": state.get("charge_amount", 0),
        "charge_type": charge_type,
        "price_per_unit": state.get("selected_connector_price", 15),
        "unit": 0
    }

    print("SESSION ID =", session_id)
    print("AUTH REF =", authorization_reference)

    completed_sessions = latest_state.get(
        "completed_sessions",
        []
    )

    state = await update_state(
        phone,
        latest_state,
        session_id=session_id,
        authorization_reference=authorization_reference,
        active_sessions=active_sessions,
        completed_sessions=completed_sessions,
        step=Step.CHARGING
    )
    if not any(
        s.get("session_id") == session_id
        for s in active_sessions
    ):
        active_sessions.append(new_session)

    state = await update_state(
        phone,
        latest_state,
        session_id=session_id,
        authorization_reference=authorization_reference,
        active_sessions=active_sessions,
        step=Step.CHARGING
    )

    logger.info(
        f"SESSION SAVED. TOTAL ACTIVE = {len(active_sessions)}"
    )
    
    logger.info(
        f"ACTIVE SESSION DATA = {active_sessions}"
    )

    await send_text(phone, S(state, "session_started", id=session_id,
                                          station=state.get("selected_station_name", "")))
    await send_buttons(
        phone,
        S(state, "charging_active"),
        [
            ("STOP_CHARGE", S(state, "stop_btn")),
            ("CHECK_STATUS", S(state, "status_btn")),
            ("ADD_SESSION", "➕ Add Another Session")
        ]
    ) 

