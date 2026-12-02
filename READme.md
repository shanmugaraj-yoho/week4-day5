
# AI Support Assistant & Email Drafter

An AI-powered customer support agent built with **FastAPI**, **Google Gemini (`gemini-3.5-flash`)**, **Retrieval-Augmented Generation (RAG)**, and tool calling. It answers customer questions grounded in uploaded policy documents, queries live CRM and Order databases, strictly refuses out-of-scope questions, and generates structured summary email drafts without sending them.

---

## Architecture Diagram

```mermaid
flowchart TD
    UI["Frontend UI<br/>(HTML / CSS / JS)"] -->|HTTPS + Strict CORS| API["FastAPI Backend<br/>(/documents, /chat, /draft-email)"]

    API -->|Document Ingestion & Similarity Search| VS[("Vector Store<br/>(Document Embeddings & Chunks)")]
    API -->|Customer & Order Lookups| TOOLS["Agent Tools<br/>(CRM Tool & Order Tool)"]
    API -->|Session History & Audit Logs| PG[("PostgreSQL<br/>(Conversations & User Records)")]
    API -->|Grounded Prompts & Structured JSON| LLM["Google Gemini API<br/>(gemini-3.5-flash)"]

    TOOLS -->|Query Customer Profile| PG
    TOOLS -->|Query Order Status| PG
```

### Component Overview

* **Frontend UI:** Responsive web interface for uploading reference files, chatting with source citations, and generating formal/friendly email drafts.
* **FastAPI Backend:** Orchestrates RAG context retrieval, regex/agent tool routing, Pydantic structured output validation, and strict CORS enforcement.
* **Vector Store:** Stores chunked policy/FAQ documents for grounded retrieval and source attribution.
* **CRM & Order Tools:** Python functions (`lookup_customer`, `check_order_status`) that fetch verified account details and shipment statuses.
* **PostgreSQL:** Persistent relational storage for customer profiles, order records, and multi-turn session transcripts.

---

## Setup Steps

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd <your-repo-folder>
```

### 2. Create and Activate a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Environment Variables

Create a `.env` file in the root directory (never commit `.env` to Git):

| Variable            | Required | Description                                                          | Example                                              |
| :------------------ | :------- | :------------------------------------------------------------------- | :--------------------------------------------------- |
| `GEMINI_API_KEY`  | Yes      | Your Google AI Studio API key for Gemini 3.5 Flash                   | `AIzaSy...`                                        |
| `ALLOWED_ORIGINS` | Yes      | Comma-separated list of allowed frontend URLs for CORS               | `http://127.0.0.1:5500,http://localhost:5500`      |
| `DATABASE_URL`    | Optional | PostgreSQL connection string (falls back to in-memory store locally) | `postgresql://user:pass@localhost:5432/support_db` |

---

## How to Run

### 1. Start the FastAPI Backend (Terminal 1)

```bash
uvicorn main:app --reload
```

* API runs at: `http://127.0.0.1:8000`
* Interactive Swagger docs: `http://127.0.0`

### 2. Start the Frontend UI (Terminal 2)

```bash
cd frontend
python -m http.server 5500
```

* Open `http://127.0.0.1:5500` in your browser.

### 3. Run Unit & End-to-End Tests

```bash
# Run mocked unit tests for CRM and Order tools
pytest test_tools.py -v

# Run all 10 E2E scenarios + secret leak check
python e2e_test.py
```

---

## Example Questions to Try

1. **Document Q&A (RAG):**
   * *"How many days do I have to return an item?"*
   * *"How long do refunds take to process?"*
2. **CRM Tool Call:**
   * *"Look up customer profile for CUST-101"*
   * *"What is the wallet balance for CUST-102?"*
3. **Order Tool Call:**
   * *"Where is my order ORD-8821?"*
4. **Out-of-Scope Refusal:**
   * *"What is the current stock price of Apple?"*
5. **Email Draft:**
   * Select **Formal** or **Friendly** tone and click **Draft email** to generate a structured summary in the text area.
