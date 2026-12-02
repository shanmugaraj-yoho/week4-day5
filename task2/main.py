import os
import re
from pathlib import Path
from typing import Dict, List, Literal, Optional
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
import time
from google.genai.errors import APIError

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError(f"GEMINI_API_KEY not found!")

app = FastAPI(title="Support Agent with Tools & E2E Suite")

client = genai.Client(
    api_key=api_key,
    http_options=types.HttpOptions(timeout=45000),
)

allowed_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5500,http://127.0.0.1:5500,http://localhost:3000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed_origins],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

# Mock Databases & Stores
SESSION_HISTORY: Dict[str, List[dict]] = {}
DOCUMENTS_STORE: Dict[str, str] = {}

CRM_DB = {
    "CUST-101": {"name": "Rahul Sharma", "tier": "Gold", "email": "rahul@example.com", "wallet_balance": 250},
    "CUST-102": {"name": "Priya Nair", "tier": "Platinum", "email": "priya@example.com", "wallet_balance": 500},
}

ORDERS_DB = {
    "ORD-8821": {"customer_id": "CUST-101", "status": "Out for delivery", "eta": "Today by 6:00 PM", "item": "Wireless Keyboard"},
    "ORD-9910": {"customer_id": "CUST-102", "status": "Delivered", "eta": "Delivered yesterday", "item": "USB-C Dock"},
}

# Tools (CRM Tool & Order Tool)
def lookup_customer(customer_id: str) -> dict:
    """Look up customer profile details from the CRM system by customer ID (e.g., CUST-101)."""
    record = CRM_DB.get(customer_id.upper())
    if not record:
        return {"found": False, "error": f"Customer {customer_id} not found in CRM."}
    return {"found": True, "customer_id": customer_id.upper(), **record}


def check_order_status(order_id: str) -> dict:
    """Check shipping status and delivery ETA for an order ID (e.g., ORD-8821)."""
    record = ORDERS_DB.get(order_id.upper())
    if not record:
        return {"found": False, "error": f"Order {order_id} not found."}
    return {"found": True, "order_id": order_id.upper(), **record}


def call_gemini_with_retry(contents: str, config: types.GenerateContentConfig, retries: int = 3):
    """Automatically retry on 429 rate-limit or transient 503/504 errors."""
    for attempt in range(retries):
        try:
            return client.models.generate_content(
                model="gemini-3.5-flash",
                contents=contents,
                config=config,
            )
        except APIError as e:
            if e.code in (429, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** (attempt + 1))  # Wait 2s, then 4s
                continue
            raise

# Schemas
class ChatRequest(BaseModel):
    session_id: str
    message: str

class ChatResponse(BaseModel):
    answer: str
    sources: List[str]
    tools_used: List[str]

class DraftEmailRequest(BaseModel):
    session_id: str
    tone: Literal["formal", "friendly"] = "formal"

class EmailDraftResponse(BaseModel):
    subject: str = Field(..., description="Polite subject line.")
    body: str = Field(..., description="Formatted email body with greeting, key points, and next steps.")

# Endpoints
@app.post("/documents")
async def upload_document(file: UploadFile = File(...)):
    raw_bytes = await file.read()
    content = raw_bytes.decode("utf-8", errors="ignore").strip()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    filename = file.filename or "policy.txt"
    DOCUMENTS_STORE[filename] = content
    return {"filename": filename, "status": "Uploaded successfully"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    history = SESSION_HISTORY.setdefault(request.session_id, [])
    history.append({"role": "user", "text": request.message})

    tools_used: List[str] = []
    tool_outputs: List[str] = []

    # Detect and execute CRM / Order tool calls
    cust_match = re.search(r"\bCUST-\d+\b", request.message, re.IGNORECASE)
    if cust_match:
        cid = cust_match.group(0).upper()
        tools_used.append("lookup_customer")
        tool_outputs.append(f"CRM Tool Result ({cid}): {lookup_customer(cid)}")

    order_match = re.search(r"\bORD-\d+\b", request.message, re.IGNORECASE)
    if order_match:
        oid = order_match.group(0).upper()
        tools_used.append("check_order_status")
        tool_outputs.append(f"Order Tool Result ({oid}): {check_order_status(oid)}")

    doc_context = (
        "\n\n".join([f"[Document: {k}]\n{v[:3000]}" for k, v in DOCUMENTS_STORE.items()])
        if DOCUMENTS_STORE
        else "No documents uploaded."
    )
    tool_context = "\n".join(tool_outputs) if tool_outputs else "No tool calls triggered."
    transcript = "\n".join([f"{m['role'].capitalize()}: {m['text']}" for m in history])

    prompt = f"""
    You are a strict, grounded customer support assistant.
    Rules:
    1. Answer ONLY using the Reference Documents, Tool Results, or Conversation History below.
    2. If the user asks something NOT covered by the documents or tools (e.g., general trivia, stock prices, unsupported policies), reply clearly: "I don't have information about that in our records or documents."
    3. Do NOT guess or fabricate details.

    Reference Documents:
    {doc_context}

    Tool Results:
    {tool_context}

    Conversation History:
    {transcript}
    """

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                thinking_config=types.ThinkingConfig(thinking_level="minimal"),
                temperature=0.2,
            ),
        )
        answer_text = response.text or "I don't have information about that."
        history.append({"role": "assistant", "text": answer_text})

        # Only attach document sources if no specific tool answered the query and docs exist
        used_sources = list(DOCUMENTS_STORE.keys()) if (DOCUMENTS_STORE and not tools_used) else []
        return ChatResponse(answer=answer_text, sources=used_sources, tools_used=tools_used)

    except Exception as e:
        history.pop()
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")


@app.post("/draft-email", response_model=EmailDraftResponse)
def draft_email(request: DraftEmailRequest):
    history = SESSION_HISTORY.get(request.session_id)
    if not history:
        raise HTTPException(status_code=404, detail="Session not found.")

    transcript = "\n".join([f"{m['role'].capitalize()}: {m['text']}" for m in history])
    tone_instruction = (
        "Use a polite, formal tone ('Dear [Name],', 'Best regards,')."
        if request.tone == "formal"
        else "Use a warm, friendly tone ('Hi [Name],', 'Cheers,')."
    )

    prompt = f"""
    Draft a summary email based on this conversation.
    Tone: {tone_instruction}
    Include greeting, bulleted Key Points, and Next Steps. Never send the email.

    Conversation:
    {transcript}
    """

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=EmailDraftResponse,
                thinking_config=types.ThinkingConfig(thinking_level="minimal"),
                temperature=0.2,
            ),
        )
        return EmailDraftResponse.model_validate_json(response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Draft failed: {str(e)}")
