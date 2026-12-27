# Vendor Invoice Browser Agent

[![browser_agent](https://github.com/rma10000/vendor-invoice-browser-agent/actions/workflows/browser_agent.yaml/badge.svg)](https://github.com/rma10000/vendor-invoice-browser-agent/actions/workflows/browser_agent.yaml)

Local AI invoice agent built with Playwright, FastAPI, and Ollama to collect supplier bills, mask UK GDPR bank data, check GB VAT rules in SQLite, and log audit hashes


## Why I Built This

Checking supplier invoices across billing portals and email attachments slows down finance teams, while sending unmasked bank details to external models breaks UK GDPR and letting unverified bills through breaks HMRC record keeping rules
This console turns invoice collection and audit checks into a controlled workflow:
* Hard Python rules come first: Nine digit UK VAT checks (^GB[0-9]{9}$), purchase order variance limits (£0.05 tolerance), and URL allowlisting run in strict Python code rather than text model guesses
* Privacy by design (UK GDPR): Bank sort codes, eight digit account numbers, and personal emails are stripped locally before any text or vision model processes the document, with a six year HMRC retention date saved on every audit entry
* Two collection modes: Run headless Playwright against a billing portal or upload PDF, image, CSV, Excel, or text files directly into the same reconciliation and Q&A workflow at £0 runtime cost


## Before and After 

### Before

* Finance staff manually log into vendor portals, download invoices, check bank details and VAT numbers by eye, and compare totals against purchase orders in spreadsheets, leaving personal data exposed in logs and risking overpayments on mismatched invoices

### After

* Auto Cleared Invoice (INV101): Playwright downloads INV101.txt from the portal, masks Sort Code: 20-00-00 into [HIDDEN_SORT_CODE], validates GB123456789 against SQLite contract rules, matches £1,200.00 against the expected ledger, and logs a SHA256 hash (MATCHED)
* Flagged Discrepancy (INV102): Catches a missing UK VAT number and a £55.00 overcharge (£595.00 billed vs £540.00 expected), stopping auto approval and flagging the case for manual sign off (NEEDS_REVIEW)
* Blocked SSRF Attempt: Rejects any browser navigation request outside 127.0.0.1,localhost (such as http://169.254.169.254) before Chromium launches


## System Design

![System Design](docs/vendorbrowsersystemdesign.svg)

## How It Works

Incoming invoices run through a controlled five step Python and SQLite pipeline:
1. Collection and Allowlist Check: Playwright navigates to the target portal (verified against ALLOWED_DOMAINS) and downloads invoice files, or users upload files directly via POST /upload with path traversal and file size guards.
2. UK GDPR PII Redaction: Regex patterns loaded from rules.yaml replace bank sort codes, account numbers, and personal emails with [HIDDEN_*] placeholders before any model call.
3. Model Summary with Offline Fallback: Sends masked text (or base64 image data for scanned receipts) wrapped in <doc> tags to local Ollama, falling back automatically to built in rules if Ollama is offline.
4. Contract Policy and VAT Verification: Queries the SQLite FTS5 policies table, checks the nine digit GB VAT format, and compares extracted totals against expected purchase orders within a £0.05 tolerance.
5. SHA256 Audit Trail and Q&A: Saves every outcome to SQLite with a six year HMRC retention timestamp and SHA256 hash, letting users ask plain English questions about the ledger via POST /ask.


## First Time Setup and Launch 
Create a virtual environment, install the Python dependencies and headless Chromium browser, and start the FastAPI server. Works 100% offline at £0 cost out of the box (optional local Ollama supported for live text and vision summaries)

### Mac and Linux 
```bash
git clone https://github.com/rma10000/vendor-invoice-browser-agent.git
cd vendor-invoice-browser-agent
python3 -m venv .venv
source .venv/bin/activate
cp .env.example .env
pip install -r requirements.txt
playwright install chromium
uvicorn app:app --reload --port 8000

```
### PowerShell 5.1
```
git clone https://github.com/rma10000/vendor-invoice-browser-agent.git; cd vendor-invoice-browser-agent 
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
pip install -r requirements.txt
playwright install chromium
uvicorn app:app --reload --port 8000
```


### Rerunning Later
You only need to install packages and Chromium once. Next time, activate your environment and start the server directly


### Mac and Linux 

```bash 
source .venv/bin/activate
uvicorn app:app --reload --port 8000

```


### PowerShell 5.1
```powershell

.\.venv\Scripts\Activate.ps1
uvicorn app:app --reload --port 8000

```

### Test Results

### Mac and Linux

```bash
pytest -v && bandit -r agent.py app.py
```


### Powershell 5.1

```powershell
pytest -v; bandit -r agent.py app.py

```
#### Verified expected outcome via `pytest` (offline suite using built-in rule fallback and temporary SQLite databases) and `bandit` (static Python security scan checking for hardcoded secrets, SQL injection, weak cryptography, and unsafe file handling):

```text
============================= test session starts ==============================
collected 3 items

test_suite.py::test_pii_redaction PASSED                                 [ 33%]
test_suite.py::test_ssrf_url_blocking PASSED                             [ 66%]
test_suite.py::test_reconciliation_and_qa PASSED                         [100%]

============================== 3 passed in 0.42s ===============================
```

| Test Case | Scenario | Verified Outcome |
| :--- | :--- | :--- |
| `test_pii_redaction` | Invoice with sort code `20-45-67`, account `87654321`, and email | Personal banking and contact details stripped before model calls |
| `test_ssrf_url_blocking` | Allowed `127.0.0.1` / `localhost` vs `169.254.169.254` and `example.com` | Local portal URLs pass; external and metadata IPs raise `ValueError` |
| `test_reconciliation_and_qa` | `INV101` (`£1,200.00`, valid GB VAT) vs `INV102` (`£595.00`, missing VAT) | `INV101` marked `MATCHED`; `INV102` flagged `NEEDS_REVIEW`; Q&A cites both |


## Engineering Trade-Offs

* Single-port hosting (app.py): FastAPI serves the web UI, mock billing portal, and API endpoints on :8000, eliminating Node.js build steps, CORS configuration, and extra ports during local runs.
* SQLite FTS5 over external vector databases: Built-in SQLite full-text search handles supplier contract and VAT rule retrieval with zero Docker containers, external servers, or paid API keys.
* Deterministic rules first: VAT regex validation, tolerance math, and SHA-256 audit hashing run in pure Python so financial checks never depend on LLM availability.

## Project Structure
```diff
@@ vendor-invoice-browser-agent/ @@
  ├── .gitignore
  ├── .env.example            # Configurable LLM provider, Ollama URL, allowed domains & limits
+ ├── rules.yaml              # External UK VAT rates, tolerance, PII regex & 6-year retention
+ ├── agent.py                # PII redaction, Playwright/file loader, FTS5 policy lookup & VAT checks
+ ├── app.py                  # FastAPI mock portal, mode-selector UI, upload & Q&A endpoints
+ ├── test_suite.py           # Offline pytest suite for PII masking, SSRF blocks & reconciliation
  ├── requirements.txt
  └── README.md
```


## Test Results from run 

![Test Results](docs/vendorbrowsertestresults.png)

* Screenshot of the server starting and working in the browser
![Test Results](docs/vendorbrowsertestresults2.png)

![Test Results](docs/vendorbrowsertestresults3.png)
