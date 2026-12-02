from pathlib import Path
from typing import Dict, List, Literal
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
import os

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError(f"GEMINI_API_KEY not found! Checked: {env_path}")

app = FastAPI(title="Email Draft Generator")
client = genai.Client(api_key=api_key)
# Mock Conversation History Store
SESSION_HISTORY: Dict[str, List[dict]] = {
    "session_order_101": [
        {"role": "user", "text": "Hi, I'm Rahul. Where is my order #ORD-8821? It was supposed to arrive yesterday."},
        {"role": "assistant", "text": "Hello Rahul! Let me check that for you. It looks like your order was delayed due to heavy rain in the transit hub."},
        {"role": "user", "text": "Oh okay, when will I get it?"},
        {"role": "assistant", "text": "It is out for delivery today and should reach you by 6:00 PM. We've also added a ₹100 credit to your wallet for the inconvenience."}
    ],
    "session_tech_202": [
        {"role": "user", "text": "Hey, I'm Priya. My dashboard keeps throwing a 502 error when I export CSVs."},
        {"role": "assistant", "text": "Hi Priya, sorry about that! Our engineering team identified a timeout bug on large CSV exports."},
        {"role": "user", "text": "Is there a workaround right now?"},
        {"role": "assistant", "text": "Yes, filtering the date range to 7 days at a time works smoothly. A permanent patch goes live tomorrow morning, and I will message you once it's deployed."}
    ]
}

# Request Schema
class DraftEmailRequest(BaseModel):
    session_id: str = Field(..., description="The ID of the chat session to summarize.")
    tone: Literal["formal", "friendly"] = Field(
        default="formal",
        description="The desired tone of the email ('formal' or 'friendly')."
    )

# Structured Output Schema
class EmailDraftResponse(BaseModel):
    subject: str = Field(..., description="A polite, clear subject line summarizing the conversation.")
    body: str = Field(
        ...,
        description="The email body including recipient greeting, bulleted key points, and next steps."
    )

# POST /draft-email Endpoint
@app.post("/draft-email", response_model=EmailDraftResponse)
def draft_email(request: DraftEmailRequest):
    history = SESSION_HISTORY.get(request.session_id)
    if not history:
        raise HTTPException(status_code=404, detail=f"Session '{request.session_id}' not found.")

    transcript = "\n".join([f"{msg['role'].capitalize()}: {msg['text']}" for msg in history])

    tone_instruction = (
        "Use a polite, formal, and professional tone (e.g., 'Dear [Name],', 'Best regards,')."
        if request.tone == "formal"
        else "Use a warm, friendly, and conversational tone (e.g., 'Hi [Name],', 'Cheers,')."
    )

    prompt = f"""
    Review the following customer support conversation and draft a summary email to the user.

    Requirements:
    1. Tone: {tone_instruction}
    2. Include in the body:
       - Recipient greeting (extract their name from the conversation, or use 'Customer' if unknown).
       - Key Points: A brief bulleted summary of what was discussed.
       - Next Steps: Clear follow-up actions or timelines.
    3. Never send the email—only generate the draft.

    Conversation Transcript:
    {transcript}
    """

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=EmailDraftResponse,
                temperature=0.3,
            ),
        )
        return EmailDraftResponse.model_validate_json(response.text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate email draft: {str(e)}")
