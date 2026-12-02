import json
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def run_tests():
    # Test 1: Order Query (Formal Tone)
    print("=== Test 1: Order Query (Formal) ===")
    response_1 = client.post(
        "/draft-email",
        json={"session_id": "session_order_101", "tone": "formal"}
    )
    print(f"Status: {response_1.status_code}")
    print(json.dumps(response_1.json(), indent=2))

    print("\n" + "=" * 45 + "\n")

    # Test 2: Tech Support Query (Friendly Tone)
    print("=== Test 2: Tech Support Query (Friendly) ===")
    response_2 = client.post(
        "/draft-email",
        json={"session_id": "session_tech_202", "tone": "friendly"}
    )
    print(f"Status: {response_2.status_code}")
    print(json.dumps(response_2.json(), indent=2))

if __name__ == "__main__":
    run_tests()
