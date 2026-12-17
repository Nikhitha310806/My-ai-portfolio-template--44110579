# Invoice Payment Extractor

A small AI tool that reads payment invoice emails and extracts the key details.
It uses Streamlit for the web page and the Groq API for the AI.

## Problem

Payment emails arrive as free text. Copying the payer name, client name and
amount into a record by hand is slow and easy to get wrong.

## What it does

1. You paste one invoice email into the app.
2. The AI extracts the **name**, **client name** and **payment amount**.
3. The result is shown on screen.
4. The result is saved as a new row in `log.md`.

## Tech used

- Python
- Streamlit
- Groq API (model: llama-3.3-70b-versatile)
- python-dotenv

## Project structure

```
2-ai-coding
|--- file_extraction.py   (the app)
|--- log.md               (results table: Name | Client name | Payment)
|--- README.md            (this file and the sample emails)
|--- .env                 (secret API key, never share)
```

## How to run

1. Install the libraries:
   `pip install streamlit groq python-dotenv`
2. Create a `.env` file with your key:
   `GROQ_API_KEY=your_key_here`
3. Start the app:
   `streamlit run file_extraction.py`
4. Open `localhost:8501` in your browser.
5. Paste one email, then click **Extract**.

## 5 sample payment invoice emails

1. Hi, this is Ravi Kumar. I have paid Rs. 15,000 to Sunrise Traders for invoice INV-101.

2. Dear team, Priya S. transferred Rs. 8,500 to Blue Star Pvt Ltd today, ref INV-102.

3. Payment of Rs. 22,300 received from Arun M. for client Green Leaf Foods, invoice INV-103.

4. Hello, Meena R. here. Sent Rs. 5,000 to Apex Solutions for invoice INV-104.

5. We, Kiran Logistics, paid Rs. 41,750 to client Metro Mart, invoice INV-105.

## Expected output (example for email 1)

```json
{"name": "Ravi Kumar", "client_name": "Sunrise Traders", "payment": "Rs. 15,000"}
```

## Test results

| Email | Name correct | Client correct | Payment correct |
|---|---|---|---|
| 1 | Pass / Fail | Pass / Fail | Pass / Fail |
| 2 | Pass / Fail | Pass / Fail | Pass / Fail |
| 3 | Pass / Fail | Pass / Fail | Pass / Fail |
| 4 | Pass / Fail | Pass / Fail | Pass / Fail |
| 5 | Pass / Fail | Pass / Fail | Pass / Fail |

## Notes

- The API key is stored in `.env` and is never written in the code.
- Do not upload `.env` to GitHub.
- Use only sample or fake data, never real personal or payment details.