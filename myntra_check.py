"""Temporary read-only check. Run python myntra_check.py YYYY-MM-DD YYYY-MM-DD
Use a Myntra seller access token at the hidden prompt, never a Unicommerce token.
Reference: https://documenter.getpostman.com/view/9567931/SWLfaSoW
"""
import argparse
import getpass
import http.client
import json
import os
import sys
from datetime import date
from urllib.parse import urlencode

HOST = "api.pretr.com"
LIMIT = 4 * 1024 * 1024


def check(token, method, start, end, route):
    query = urlencode(dict(fromDate=start, toDate=end, pageNo=0, pageSize=4))
    path = f"/partner/v4/payments/{route}/{method}?{query}"
    conn = http.client.HTTPSConnection(HOST, timeout=15)
    try:
        conn.request("GET", path, headers={"access_token": token,
                     "x-partner-store": "MYNTRA", "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status in (401, 403):
            return False, f"HTTP {response.status}: access denied. Check token and permissions."
        if response.status == 404:
            return False, "HTTP 404: confirm route with Myntra. The documentation and example differ."
        if response.status != 200:
            return False, f"HTTP {response.status}: request unsuccessful."
        body = response.read(LIMIT + 1)
        if len(body) > LIMIT:
            return False, "Response exceeds test limit."
        payload = json.loads(body)
        if not isinstance(payload, dict):
            return False, "Unknown response format."
        status = str(payload.get("statusType", "")).upper()
        code = str(payload.get("statusCode", ""))
        if status not in ("", "SUCCESS") or code != "200" or payload.get("error") or payload.get("success") is False:
            return False, "API error or unrecognised success format. Access unconfirmed."
        data = payload.get("data")
        if data is None:
            data = payload.get("result")
        if not isinstance(data, (dict, list)):
            return False, "HTTP 200 but no recognised data container. Verify response schema."
        count = f"{len(data)} entries" if isinstance(data, list) else "object received"
        return True, f"Payment API responded (HTTP 200), first page only: {count}."
    except (OSError, ValueError, http.client.HTTPException, RecursionError):
        return False, "Connection or response error. Check network and JSON format."
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Check one page of Myntra payments. No records are saved.")
    parser.add_argument("start", type=date.fromisoformat)
    parser.add_argument("end", type=date.fromisoformat)
    parser.add_argument("--method", choices=["PREPAID", "POSTPAID"], default="POSTPAID")
    parser.add_argument("--route", choices=["history", "payment-history"], default="history",
                        help="Use the route confirmed for your account. The example uses payment-history.")
    args = parser.parse_args()
    if args.start > args.end:
        parser.error("Start must be on or before end.")
    token = os.environ.get("MYNTRA_ACCESS_TOKEN")
    if not token and sys.stdin.isatty():
        token = getpass.getpass("Myntra seller access token (hidden): ")
    if not token or not token.isascii() or not token.isprintable() or any(c.isspace() for c in token):
        parser.error("A valid Myntra access token is required.")
    ok, message = check(token, args.method, args.start, args.end, args.route)
    print(message)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
