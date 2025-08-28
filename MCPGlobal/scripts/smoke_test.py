#!/usr/bin/env python3
"""
scripts/smoke_test.py
Run the golden-path E2E test headless:
1. Call /api/po/propose with a low-stock item.
2. Verify PO draft response.
3. Simulate Slack "Approve" webhook.
4. Verify PO status is "Ordered".
"""

import os
import sys
import json
import requests

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

def fail(msg):
    print(f"[FAIL] {msg}")
    sys.exit(1)

def ok(msg):
    print(f"[ OK ] {msg}")

def main():
    # 1) Propose PO
    body = {
        "outlet_id": "demo-outlet",
        "items": [
            {"sku": "ITEM001", "qty": 5}
        ]
    }
    r = requests.post(f"{BASE_URL}/api/po/propose", json=body)
    if r.status_code != 200:
        fail(f"propose returned {r.status_code}")
    draft = r.json()
    po_id = draft.get("po_id")
    if not po_id:
        fail("no po_id in propose response")
    ok(f"PO proposed, id={po_id}")

    # 2) Simulate Slack Approve (normally Slack posts form-encoded payload)
    payload = {
        "type": "block_actions",
        "user": {"id": "U12345", "username": "demo_manager"},
        "actions": [
            {"action_id": "po_approve", "value": f"approve|{po_id}"}
        ]
    }
    r2 = requests.post(
        f"{BASE_URL}/api/slack/interact",
        data={"payload": json.dumps(payload)},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if r2.status_code != 200:
        fail(f"slack/interact returned {r2.status_code}")
    ok("Slack approval simulated")

    # 3) Verify PO status
    r3 = requests.get(f"{BASE_URL}/api/po/{po_id}")
    if r3.status_code != 200:
        fail(f"get po returned {r3.status_code}")
    record = r3.json()
    if record.get("status") != "Ordered":
        fail(f"status={record.get('status')} expected Ordered")
    ok("PO status verified as Ordered")

    print("Smoke test PASSED")

if __name__ == "__main__":
    main()