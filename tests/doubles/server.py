"""Stand-ins for Razorpay and Shiprocket, for automated tests only. Passing against these proves our logic, not the real integrations.
Run alone for browser tests: python tests/doubles/server.py 9900"""
import hashlib
import hmac
import json
import secrets
import sys
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

KEY_ID, KEY_SECRET, HOOK_SECRET = "rzp_test_double", "double-key-secret", "double-hook-secret"  # noqa: S105 - not real keys


class State:
    def __init__(self) -> None:
        self.orders: dict[str, dict] = {}
        self.payments: dict[str, dict] = {}
        self.refunds: dict[str, dict] = {}
        self.shipments: dict[str, dict] = {}
        self.calls: list[tuple[str, str, Any]] = []
        self.fail: dict[str, int] = {}  # path fragment: http status to answer once
        self.serviceable = True
        self.courier_down = False

    def pay(self, order_id: str, status: str = "captured", amount: int | None = None, method: str = "upi") -> dict[str, str]:
        """What a customer does inside Razorpay Checkout."""
        o = self.orders[order_id]
        pid = "pay_" + secrets.token_hex(7)
        self.payments[pid] = {"id": pid, "entity": "payment", "amount": amount or o["amount"], "currency": "INR", "status": status, "order_id": order_id, "method": method, "captured": status == "captured",
                              "error_description": "Payment was declined by the bank" if status == "failed" else None, "created_at": int(time.time())}
        return {"razorpay_payment_id": pid, "razorpay_order_id": order_id, "razorpay_signature": hmac.new(KEY_SECRET.encode(), f"{order_id}|{pid}".encode(), hashlib.sha256).hexdigest()}

    def event(self, kind: str, payment_id: str = "", refund_id: str = "") -> tuple[bytes, str]:
        """A signed webhook body."""
        payload: dict[str, Any] = {}
        if payment_id:
            payload["payment"] = {"entity": self.payments[payment_id]}
        if refund_id:
            payload["refund"] = {"entity": self.refunds[refund_id]}
        raw = json.dumps({"entity": "event", "event": kind, "payload": payload, "created_at": int(time.time())}).encode()
        return raw, hmac.new(HOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()


state = State()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a: Any) -> None:
        pass

    def reply(self, body: Any, status: int = 200) -> None:
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.reply({})

    def do_GET(self) -> None:
        self.route("GET", {})

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            body = json.loads(raw or b"{}")
        except ValueError:
            body = {k: v[0] for k, v in parse_qs(raw.decode()).items()}
        self.route("POST", body)

    def route(self, method: str, body: Any) -> None:
        path = urlparse(self.path).path
        state.calls.append((method, path, body))
        for frag, status in list(state.fail.items()):
            if frag in path:
                del state.fail[frag]
                return self.reply({"error": {"code": "BAD_REQUEST_ERROR" if status == 400 else "SERVER_ERROR", "description": "Simulated failure"}}, status)
        p = [x for x in path.split("/") if x and x != "v1"]
        match (method, *p):
            case ("GET", "_health"):
                self.reply({"ok": True})
            case ("POST", "_test", "pay"):
                self.reply(state.pay(body["order_id"], body.get("status", "captured")))
            # Razorpay
            case ("POST", "orders"):
                oid = "order_" + secrets.token_hex(7)
                state.orders[oid] = {"id": oid, "entity": "order", "amount": int(body["amount"]), "currency": body["currency"], "receipt": body.get("receipt"), "status": "created"}
                self.reply(state.orders[oid])
            case ("GET", "orders", oid, "payments"):
                found = [x for x in state.payments.values() if x["order_id"] == oid]
                self.reply({"entity": "collection", "count": len(found), "items": found})
            case ("GET", "payments", pid):
                self.reply(state.payments[pid]) if pid in state.payments else self.reply({"error": {"code": "BAD_REQUEST_ERROR", "description": "The id provided does not exist"}}, 400)
            case ("POST", "payments", pid, "capture"):
                state.payments[pid].update(status="captured", captured=True)
                self.reply(state.payments[pid])
            case ("POST", "payments", pid, "refund"):
                rid = "rfnd_" + secrets.token_hex(7)
                state.refunds[rid] = {"id": rid, "entity": "refund", "amount": int(body["amount"]), "payment_id": pid, "status": "processed", "notes": body.get("notes") or {}}
                self.reply(state.refunds[rid])
            case ("GET", "payments", pid, "refunds"):
                found = [x for x in state.refunds.values() if x["payment_id"] == pid]
                self.reply({"entity": "collection", "count": len(found), "items": found})
            # Shiprocket
            case ("POST", "auth", "login"):
                self.reply({"token": "double-token"})
            case ("GET", "courier", "serviceability"):
                if state.courier_down:
                    return self.reply({"message": "Service unavailable"}, 503)
                rows = [{"courier_company_id": 24, "courier_name": "Test Courier Surface", "rate": 72.5, "cod": 1, "etd": "Jan 05, 2027"}, {"courier_company_id": 51, "courier_name": "Test Courier Air", "rate": 118, "cod": 0, "etd": "Jan 02, 2027"}]
                self.reply({"status": 200, "data": {"available_courier_companies": rows if state.serviceable else []}})
            case ("POST", "orders", "create", kind):
                sid = str(len(state.shipments) + 7000)
                state.shipments[sid] = {"kind": kind, "body": body, "awb": f"TST{sid}"}
                self.reply({"order_id": int(sid) + 100000, "shipment_id": int(sid), "status": "NEW"})
            case ("POST", "courier", "assign", "awb"):
                self.reply({"awb_assign_status": 1, "response": {"data": {"awb_code": f"TST{body['shipment_id']}", "courier_name": "Test Courier Surface"}}})
            case ("POST", "courier", "generate", "pickup"):
                self.reply({"pickup_status": 1, "response": {"pickup_scheduled_date": (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d 09:00:00")}})
            case ("POST", "courier", "generate", "label"):
                self.reply({"label_created": 1, "label_url": "https://example.invalid/label.pdf"})
            case ("GET", "courier", "track", "awb", awb):
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self.reply({"tracking_data": {"track_status": 1, "shipment_track": [{"awb_code": awb, "current_status": "In Transit"}], "shipment_track_activities": [{"date": now, "status": "X-UCI", "activity": "In transit to hub", "location": "Chennai", "sr-status-label": "IN TRANSIT"}]}})
            case ("POST", "orders", "cancel") | ("POST", "ndr", _, "action"):
                self.reply({"status": 200})
            case _:
                self.reply({"message": f"No test double for {method} {path}"}, 404)


def serve(port: int = 0) -> ThreadingHTTPServer:
    s = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


if __name__ == "__main__":
    server = serve(int(sys.argv[1]) if len(sys.argv) > 1 else 9900)
    print(f"Test doubles on http://127.0.0.1:{server.server_port}", flush=True)
    threading.Event().wait()
