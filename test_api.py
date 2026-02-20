"""Full BarneyBot API test suite."""
import urllib.request
import json
import sys

BASE = "http://127.0.0.1:5000"
passed = 0
failed = 0


def test(name, method, path, body=None, headers=None, expect_status=200, expect_action=None, expect_contains=None):
    global passed, failed
    url = BASE + path
    data = json.dumps(body).encode() if body else None
    hdrs = headers or {}
    if data:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        resp = urllib.request.urlopen(req)
        code = resp.status
        result = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        code = e.code
        try:
            result = json.loads(e.read())
        except Exception:
            result = {}
    except Exception as e:
        print(f"  FAIL {name}: {e}")
        failed += 1
        return

    ok = True
    if code != expect_status:
        print(f"  FAIL {name}: expected status {expect_status}, got {code}")
        ok = False
    if expect_action and result.get("action") != expect_action:
        print(f"  FAIL {name}: expected action={expect_action}, got {result.get('action')}")
        ok = False
    if expect_contains and expect_contains not in json.dumps(result):
        print(f"  FAIL {name}: expected '{expect_contains}' in response")
        ok = False
    if ok:
        print(f"  PASS {name}")
        passed += 1
    else:
        failed += 1
        print(f"       Response: {json.dumps(result)[:300]}")


print("=== BarneyBot API Test Suite ===\n")

# Test 1: Health
test("Health check", "GET", "/health",
     expect_status=200, expect_contains="ok")

# Test 2: Non-RRP -> reply
test("Non-RRP reply", "POST", "/process-email",
     body={"sender_name": "Michelle H", "subject": "SRI KOTA",
           "body": "Dear @Barney W, Not under RRP. Kindly advise."},
     expect_action="reply", expect_contains="non-RRP")

# Test 3: RRP with number -> reply
test("RRP with number", "POST", "/process-email",
     body={"sender_name": "Chan Yee Fong", "subject": "HTAR",
           "body": "Dear @Barney W, RRP 1234, please proceed."},
     expect_action="reply", expect_contains="RRP")

# Test 4: Done Inv/DO -> skip
test("Done Inv/DO skip", "POST", "/process-email",
     body={"sender_name": "Michelle H", "subject": "PIL AMPANG",
           "body": "Dear @Barney W, Done - Inv/DO : 100268427"},
     expect_action="skip", expect_contains="Completion")

# Test 5: Done - S number -> skip
test("Done S-number", "POST", "/process-email",
     body={"sender_name": "Michelle H", "subject": "HTAR",
           "body": "Dear @Barney W, Done - S500050956"},
     expect_action="skip", expect_contains="Completion")

# Test 6: Not addressed to Barney -> skip
test("Not to Barney", "POST", "/process-email",
     body={"sender_name": "Izaaz M", "subject": "Delivery",
           "body": "Dear @Michelle H, Please proceed."},
     expect_action="skip", expect_contains="Not addressed")

# Test 7: Acknowledgement -> skip
test("Ack only (Noted)", "POST", "/process-email",
     body={"sender_name": "Shwuni Ng", "subject": "Re: delivery",
           "body": "Dear @Barney W, Noted."},
     expect_action="skip", expect_contains="cknowledgement")

# Test 8: With conditions (upon customer request)
test("With conditions", "POST", "/process-email",
     body={"sender_name": "Shwuni Ng", "subject": "Delivery",
           "body": "Dear @Barney W, RRP 5678 upon customer request"},
     expect_action="reply", expect_contains="customer request")

# Test 9: Thread - Done in quoted part only (should still reply)
test("Done in thread only", "POST", "/process-email",
     body={"sender_name": "Shwuni Ng", "subject": "Stock",
           "body": "Dear @Barney W, Non RRP. Kindly proceed.\r\n\r\nWarm regards,\r\n\r\nShwuni Ng\r\n\r\nFrom: Michelle H\r\nDone - Inv/DO sent"},
     expect_action="reply", expect_contains="non-RRP")

# Test 10: PO number extraction
test("PO number", "POST", "/process-email",
     body={"sender_name": "Nazatul A", "subject": "Delivery",
           "body": "Dear @Barney W, PO2511006025 non RRP please proceed"},
     expect_action="reply", expect_contains="PO2511006025")

# Test 11: Empty body -> 400
test("Empty body", "POST", "/process-email",
     expect_status=400)

# Test 12: Done. (generic) -> skip
test("Done generic", "POST", "/process-email",
     body={"sender_name": "Michelle H", "subject": "Delivery update",
           "body": "Dear @Barney W, Done."},
     expect_action="skip", expect_contains="Completion")

print(f"\n=== Results: {passed}/{passed + failed} passed ===")
if failed:
    print("SOME TESTS FAILED!")
    sys.exit(1)
else:
    print("ALL TESTS PASSED!")
