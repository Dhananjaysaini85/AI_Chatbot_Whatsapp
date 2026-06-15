# ⚡ Ecoplug EV Charging WhatsApp Bot

A production-ready WhatsApp chatbot for EV charging station discovery, wallet management, charging session control, and customer support.

Built using Python, WhatsApp Cloud API, Redis/DynamoDB-based state management, and Ecoplug charging APIs.

---

## 🚀 Features

### 🔐 Authentication & User Management

* OTP-based mobile login
* New user registration
* Profile management
* Multi-language support (English & Hindi)
* Session persistence

### ⚡ Charger Discovery

* Find nearby EV charging stations using live location
* Search stations manually by city or station name
* Save favourite stations
* Recent station history

### 🔌 Charging Operations

* View available chargers and connectors
* Connector availability status
* Start charging sessions
* Stop charging sessions
* Multiple simultaneous charging sessions
* Live charging session monitoring

### 💳 Wallet Management

* View wallet balance
* Add money using PhonePe payment gateway
* Payment status verification
* Low balance alerts
* Wallet transaction history

### 📊 Session Monitoring

* Real-time charging status
* Energy consumption tracking
* Cost tracking
* Active session management
* Charging history

### 🆘 Support & FAQ

* Frequently Asked Questions
* Connector guidance
* Payment assistance
* Troubleshooting support

---

## 🏗️ System Architecture

```text
User (WhatsApp)
        │
        ▼
WhatsApp Cloud API
        │
        ▼
FastAPI Webhook Server
        │
 ┌──────┼─────────┐
 ▼      ▼         ▼
State  Payment   Ecoplug APIs
Store  Gateway
 │
 ▼
Redis / DynamoDB
```

---

## 🛠️ Tech Stack

### Backend

* Python 3.11+
* FastAPI
* Uvicorn

### Messaging

* WhatsApp Cloud API
* Meta Business Platform

### Database & State Management

* Redis
* DynamoDB

### API Integration

* HTTPX (Async API calls)
* Ecoplug Charging APIs

### Payments

* PhonePe Payment Gateway

### Deployment

* AWS EC2
* AWS Lambda (Optional)
* AWS API Gateway

---

## 📂 Project Structure

```text
project/
│
├── main.py
├── bot.py
├── whatsapp.py
├── company_api.py
├── state_store.py
├── payment.py
├── config.py
│
├── requirements.txt
├── README.md
│
└── assets/
```

---

## 🔄 User Flow

### New User Journey

```text
User sends "Hi"
        │
        ▼
Welcome Template
        │
        ▼
Language Selection
        │
        ▼
Mobile Number
        │
        ▼
OTP Verification
        │
        ▼
Registration/Login
        │
        ▼
Home Menu
```

---

### Charging Flow

```text
Find Charger
      │
      ▼
Select Station
      │
      ▼
Choose Connector
      │
      ▼
Select Charging Amount
      │
      ▼
Start Session
      │
      ▼
Live Monitoring
      │
      ▼
Stop Session
      │
      ▼
Charging Summary
```

---

## 🌐 Supported Features

| Feature               | Status |
| --------------------- | ------ |
| OTP Login             | ✅      |
| Registration          | ✅      |
| Wallet Balance        | ✅      |
| Add Money             | ✅      |
| Nearby Chargers       | ✅      |
| Manual Station Search | ✅      |
| Favourite Stations    | ✅      |
| Live Charging Status  | ✅      |
| Start Charging        | ✅      |
| Stop Charging         | ✅      |
| Multi Session Support | ✅      |
| Charging History      | ✅      |
| English Language      | ✅      |
| Hindi Language        | ✅      |

---

## 🔑 Environment Variables

Create a `.env` file:

```env
VERIFY_TOKEN=your_verify_token

APP_SECRET=your_app_secret

WHATSAPP_TOKEN=your_whatsapp_token

PHONE_NUMBER_ID=your_phone_number_id

EV_BASE_URL=https://api.ecoplug.in

EV_DOMAIN=ecoplug

REDIS_URL=redis://localhost:6379

PHONEPE_MERCHANT_ID=xxxx

PHONEPE_SALT_KEY=xxxx
```

---

## ▶️ Installation

### Clone Repository

```bash
git clone https://github.com/yourusername/ecoplug-whatsapp-bot.git

cd ecoplug-whatsapp-bot
```

### Create Virtual Environment

```bash
python -m venv venv
```

### Activate Environment

Windows

```bash
venv\Scripts\activate
```

Linux/Mac

```bash
source venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Server

```bash
uvicorn main:app --reload
```

Server:

```text
http://127.0.0.1:8000
```

---

## 📱 WhatsApp Template

### Welcome Template

Features:

* Ecoplug branding
* Dynamic user name/mobile
* Language selection
* Service overview
* Quick reply buttons

Supported Buttons:

```text
🇬🇧 English
🇮🇳 हिन्दी
```

---

## 📈 Future Enhancements

* QR based charging
* Vehicle profile management
* Charging invoice PDF
* Push notifications
* Route planning
* AI-based charging recommendations
* Predictive charger availability

---

## 🔒 Security Features

* OTP authentication
* Token validation
* Secure webhook verification
* Sensitive data masking
* Session management
* Payment verification

---

## 👨‍💻 Author

**Dhananjay**

EV Charging Automation & WhatsApp Bot Development

---

## 📄 License

This project is developed for learning, research, and production deployment purposes.
