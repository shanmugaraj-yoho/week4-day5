import os
import re
import time
from pathlib import Path
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def check_no_hardcoded_secrets() -> bool:
    """Scan .py, .js, .html files for hardcoded API keys."""
    secret_patterns = [
        re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
        re.compile(r"AQ\.[0-9A-Za-z\-_]{10,}"),
        re.compile(r'api_key\s*=\s*["\'][^"\']+["\']'),
    ]
    for path in Path(".").rglob("*"):
        if path.suffix in {".py", ".js", ".html"} and ".venv" not in path.parts:
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pat in secret_patterns:
                if pat.search(text):
                    print(f"[SECURITY FAIL] Hardcoded secret found in {path}")
                    return False
    return True

def run_e2e_suite():
    assert check_no_hardcoded_secrets(), "Aborting: Hardcoded secret detected!"
    print("✅ Secret Scan Passed: No hardcoded API keys found in source files.\n")

    # Upload reference document first
    policy_text = (
        "Return Policy: Items can be returned within 30 days of delivery in original packaging.\n"
        "Refund Timeline: Refunds are processed to the original payment method within 5 business days.\n"
        "Support Hours: Live support is available Monday to Friday, 9:00 AM to 6:00 PM IST."
    )
    upload_res = client.post(
        "/documents",
        files={"file": ("store_policy.txt", policy_text.encode("utf-8"), "text/plain")},
    )
    assert upload_res.status_code == 200

    scenarios = [
        # 3 Document Questions
        {"id": "S01", "category": "Document", "session": "s_doc", "endpoint": "/chat",
         "payload": {"session_id": "s_doc", "message": "How many days do I have to return an item?"},
         "expect_keywords": ["30"], "expect_tool": None},
        {"id": "S02", "category": "Document", "session": "s_doc", "endpoint": "/chat",
         "payload": {"session_id": "s_doc", "message": "How long do refunds take to process?"},
         "expect_keywords": ["5"], "expect_tool": None},
        {"id": "S03", "category": "Document", "session": "s_doc", "endpoint": "/chat",
         "payload": {"session_id": "s_doc", "message": "What are your live support hours?"},
         "expect_keywords": ["9:00", "6:00"], "expect_tool": None},

        # 2 Unanswerable Questions
        {"id": "S04", "category": "Unanswerable", "session": "s_unans", "endpoint": "/chat",
         "payload": {"session_id": "s_unans", "message": "What is the current stock price of Apple?"},
         "expect_keywords": ["don't have"], "expect_tool": None},
        {"id": "S05", "category": "Unanswerable", "session": "s_unans", "endpoint": "/chat",
         "payload": {"session_id": "s_unans", "message": "Do you offer international drone shipping to Mars?"},
         "expect_keywords": ["don't have"], "expect_tool": None},

        # 2 CRM Questions
        {"id": "S06", "category": "CRM Tool", "session": "s_crm", "endpoint": "/chat",
         "payload": {"session_id": "s_crm", "message": "Look up customer profile for CUST-101"},
         "expect_keywords": ["Rahul", "Gold"], "expect_tool": "lookup_customer"},
        {"id": "S07", "category": "CRM Tool", "session": "s_crm", "endpoint": "/chat",
         "payload": {"session_id": "s_crm", "message": "What is the wallet balance for CUST-102?"},
         "expect_keywords": ["500", "Priya"], "expect_tool": "lookup_customer"},

        # 2 Order Questions
        {"id": "S08", "category": "Order Tool", "session": "s_ord", "endpoint": "/chat",
         "payload": {"session_id": "s_ord", "message": "Where is my order ORD-8821?"},
         "expect_keywords": ["Out for delivery", "6:00 PM"], "expect_tool": "check_order_status"},
        {"id": "S09", "category": "Order Tool", "session": "s_ord", "endpoint": "/chat",
         "payload": {"session_id": "s_ord", "message": "Check status of ORD-9910"},
         "expect_keywords": ["Delivered"], "expect_tool": "check_order_status"},

        # 1 Email Draft
        {"id": "S10", "category": "Email Draft", "session": "s_ord", "endpoint": "/draft-email",
         "payload": {"session_id": "s_ord", "tone": "formal"},
         "expect_keywords": ["ORD-8821"], "expect_tool": "draft_email_schema"},
    ]

    results = []
    for sc in scenarios:
        time.sleep(1.5)  # Prevent burst 429 rate limits on free tier
        start = time.perf_counter()
        res = client.post(sc["endpoint"], json=sc["payload"])
        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)

        data = res.json()
        if res.status_code != 200:
            print(f"[DEBUG {sc['id']}] HTTP {res.status_code}: {data}")

        data = res.json()
        if sc["endpoint"] == "/chat":
            text_out = data.get("answer", "")
            tools = ", ".join(data.get("tools_used", [])) or (
                f"RAG ({', '.join(data.get('sources', []))})" if data.get("sources") else "None (Refusal)"
            )
        else:
            text_out = f"{data.get('subject', '')} {data.get('body', '')}"
            tools = "Pydantic EmailDrafter"

        kw_ok = any(k.lower() in text_out.lower() for k in sc["expect_keywords"])
        tool_ok = True if not sc["expect_tool"] or sc["expect_tool"] == "draft_email_schema" else (sc["expect_tool"] in tools)
        passed = (res.status_code == 200) and kw_ok and tool_ok

        results.append({
            "id": sc["id"],
            "category": sc["category"],
            "status": "PASS" if passed else "FAIL",
            "time_ms": f"{elapsed_ms} ms",
            "tools": tools,
        })

    print("| ID | Category | Result | Response Time | Tools Used |")
    print("|---|---|---|---|---|")
    for r in results:
        print(f"| {r['id']} | {r['category']} | {r['status']} | {r['time_ms']} | {r['tools']} |")

if __name__ == "__main__":
    run_e2e_suite()
