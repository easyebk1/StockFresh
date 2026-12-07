# StockFresh

StockFresh is a Streamlit app for tracking product expiry dates with a local SQLite database.

## Setup

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Run

```bash
.venv/bin/streamlit run app.py
```

## What it does

- Add, edit, and delete products
- Search and sort products
- Highlight expiry status (expired, <=7 days, <=30 days, OK)
- Export product list to CSV
- Send optional expiry report via SMTP (TLS)

## SMTP notes

- Typical host/port: `smtp.gmail.com:587`
- Use a valid SMTP username/password (for Gmail, use an App Password)
- Fill both sender and recipient email fields before sending the report

## Run tests

```bash
.venv/bin/python -m unittest -v
```
