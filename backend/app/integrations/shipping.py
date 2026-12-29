"""Shipping adapters. A provider either returns what the carrier said or raises; nothing here is ever invented."""
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from ..config import config
from ..india import STATES

IST = ZoneInfo("Asia/Kolkata")


class ShippingError(Exception):
    pass


@dataclass
class Rate:
    code: str
    name: str
    price: Decimal
    cod: bool
    eta_text: str = ""       # exactly what the carrier or the store's own rule says; blank when unknown
    source: str = "store"    # store | carrier


@dataclass
class Parcel:
    weight_g: int
    length_cm: Decimal
    width_cm: Decimal
    height_cm: Decimal


@dataclass
class ShipmentResult:
    provider_order_id: str | None = None
    provider_shipment_id: str | None = None
    awb: str | None = None
    courier: str = ""
    label_url: str = ""
    pickup: str = ""
    tracking_url: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class TrackPoint:
    status: str
    occurred_at: datetime
    location: str = ""
    description: str = ""


class ShippingProvider(ABC):
    """Implement this for a new carrier and register it in PROVIDERS."""
    code: str
    live = False

    @abstractmethod
    def rates(self, pickup: str, drop: str, parcel: Parcel, cod: bool) -> list[Rate]: ...
    @abstractmethod
    def create(self, order: Any, parcel: Parcel, pickup_location: str, courier_id: str | None) -> ShipmentResult: ...
    @abstractmethod
    def create_return(self, order: Any, items: list[tuple[Any, int]], parcel: Parcel, warehouse: Any, number: str) -> ShipmentResult: ...
    @abstractmethod
    def track(self, awb: str) -> tuple[str, list[TrackPoint]]: ...
    @abstractmethod
    def cancel(self, provider_order_id: str) -> None: ...
    @abstractmethod
    def ndr_action(self, awb: str, action: str, comment: str) -> None: ...


class Shiprocket(ShippingProvider):
    """Shiprocket external API v1. Tokens last 10 days; we refresh after 8 or on a 401."""
    code, live = "shiprocket", True
    _token: str | None = None
    _token_at = 0.0
    _lock = threading.Lock()

    def _login(self) -> str:
        with self._lock:
            if self._token and time.time() - self._token_at < 8 * 86400:
                return self._token
            r = httpx.post(f"{config.shiprocket_base_url}/auth/login", timeout=15,
                           json={"email": config.shiprocket_email, "password": config.shiprocket_password})
            if r.status_code != 200 or not r.json().get("token"):
                raise ShippingError("Shiprocket sign-in failed. Check the API user in the server settings.")
            Shiprocket._token, Shiprocket._token_at = r.json()["token"], time.time()
            return Shiprocket._token

    def _call(self, method: str, path: str, **kw: Any) -> dict[str, Any]:
        try:
            for attempt in (1, 2):
                r = httpx.request(method, f"{config.shiprocket_base_url}{path}", timeout=20,
                                  headers={"Authorization": f"Bearer {self._login()}"}, **kw)
                if r.status_code == 401 and attempt == 1:
                    Shiprocket._token = None
                    continue
                break
        except httpx.HTTPError as e:
            raise ShippingError(f"Shiprocket could not be reached ({type(e).__name__}).") from e
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code >= 400:
            errors = body.get("errors")
            detail = "; ".join(f"{k}: {v[0] if isinstance(v, list) else v}" for k, v in errors.items()) if isinstance(errors, dict) else ""
            raise ShippingError(f"Shiprocket: {detail or body.get('message') or f'error {r.status_code}'}"[:280])
        return body

    def rates(self, pickup: str, drop: str, parcel: Parcel, cod: bool) -> list[Rate]:
        body = self._call("GET", "/courier/serviceability/", params={
            "pickup_postcode": pickup, "delivery_postcode": drop, "weight": f"{parcel.weight_g / 1000:.3f}", "cod": int(cod),
            "length": int(parcel.length_cm), "breadth": int(parcel.width_cm), "height": int(parcel.height_cm)})
        found = (body.get("data") or {}).get("available_courier_companies") or []
        return [Rate(code=f"sr:{c['courier_company_id']}", name=c.get("courier_name", "Courier"), price=Decimal(str(c["rate"])),
                     cod=bool(c.get("cod")), eta_text=str(c.get("etd") or ""), source="carrier") for c in found if c.get("rate") is not None]

    @staticmethod
    def _items(pairs: list[tuple[Any, int]]) -> list[dict]:
        return [{"name": i.name[:200], "sku": i.sku[:50], "units": q, "selling_price": float(round(i.line_total / i.qty, 2)),
                 "hsn": i.hsn_code or ""} for i, q in pairs]

    @staticmethod
    def _person(prefix: str, a: dict[str, Any], email: str) -> dict[str, Any]:
        first, _, last = a["name"].partition(" ")
        return {f"{prefix}_customer_name": first, f"{prefix}_last_name": last, f"{prefix}_address": a["line1"][:80],
                f"{prefix}_address_2": a.get("line2", ""), f"{prefix}_city": a["city"], f"{prefix}_pincode": a["pincode"],
                f"{prefix}_state": STATES[a["state_code"]], f"{prefix}_country": "India", f"{prefix}_email": email,
                f"{prefix}_phone": a["phone"].removeprefix("+91")}

    @staticmethod
    def _box(p: Parcel) -> dict[str, float]:
        return {"length": float(p.length_cm), "breadth": float(p.width_cm), "height": float(p.height_cm), "weight": p.weight_g / 1000}

    def create(self, order: Any, parcel: Parcel, pickup_location: str, courier_id: str | None) -> ShipmentResult:
        body = self._call("POST", "/orders/create/adhoc", json={
            "order_id": order.number, "order_date": order.created_at.astimezone(IST).strftime("%Y-%m-%d %H:%M"),
            "pickup_location": pickup_location, **self._person("billing", order.billing_address, order.email),
            "shipping_is_billing": False, **self._person("shipping", order.shipping_address, order.email),
            "order_items": self._items([(i, i.qty) for i in order.items]),
            "payment_method": "COD" if order.payment_method == "cod" and order.payment_status != "paid" else "Prepaid",
            "shipping_charges": float(order.shipping_total + order.cod_fee), "sub_total": float(order.grand_total - order.shipping_total - order.cod_fee),
            "customer_gstin": order.gstin, **self._box(parcel)})
        if not body.get("shipment_id"):
            raise ShippingError(f"Shiprocket did not create the shipment: {body.get('message') or 'no shipment id returned'}")
        out = ShipmentResult(str(body["order_id"]), str(body["shipment_id"]))
        self._fulfil(out, courier_id)
        return out

    def _fulfil(self, out: ShipmentResult, courier_id: str | None, is_return: bool = False) -> None:
        """AWB, label and pickup are separate calls. A failure is reported, and the shipment that exists is kept."""
        try:
            req: dict[str, Any] = {"shipment_id": out.provider_shipment_id}
            if courier_id:
                req["courier_id"] = courier_id
            if is_return:
                req["is_return"] = 1
            data = ((self._call("POST", "/courier/assign/awb", json=req).get("response") or {}).get("data") or {})
            out.awb, out.courier = data.get("awb_code") or None, data.get("courier_name") or ""
            if not out.awb:
                out.warnings.append("No AWB was assigned. Assign one in Shiprocket, then refresh this shipment.")
                return
            out.tracking_url = f"https://shiprocket.co/tracking/{out.awb}"
            if not is_return:
                pick = self._call("POST", "/courier/generate/pickup", json={"shipment_id": [out.provider_shipment_id]})
                out.pickup = str((pick.get("response") or {}).get("pickup_scheduled_date") or "")
                out.label_url = str(self._call("POST", "/courier/generate/label", json={"shipment_id": [out.provider_shipment_id]}).get("label_url") or "")
        except ShippingError as e:
            out.warnings.append(str(e))

    def create_return(self, order: Any, items: list[tuple[Any, int]], parcel: Parcel, warehouse: Any, number: str) -> ShipmentResult:
        dest = {"name": warehouse.name, "line1": warehouse.address, "line2": "", "city": warehouse.name, "pincode": warehouse.pincode,
                "state_code": warehouse.state_code, "phone": order.phone}
        body = self._call("POST", "/orders/create/return", json={
            "order_id": number, "order_date": datetime.now(IST).strftime("%Y-%m-%d"),
            **self._person("pickup", order.shipping_address, order.email), **self._person("shipping", dest, order.email),
            "order_items": self._items(items), "payment_method": "Prepaid",
            "sub_total": float(sum(i.line_total * q / i.qty for i, q in items)), **self._box(parcel)})
        if not body.get("shipment_id"):
            raise ShippingError("Shiprocket did not create the return pickup.")
        out = ShipmentResult(str(body["order_id"]), str(body["shipment_id"]))
        self._fulfil(out, None, is_return=True)
        return out

    def track(self, awb: str) -> tuple[str, list[TrackPoint]]:
        data = self._call("GET", f"/courier/track/awb/{awb}").get("tracking_data") or {}
        heads = data.get("shipment_track") or [{}]
        points = [p for a in data.get("shipment_track_activities") or [] if (p := parse_activity(a))]
        return str(heads[0].get("current_status") or ""), points

    def cancel(self, provider_order_id: str) -> None:
        self._call("POST", "/orders/cancel", json={"ids": [int(provider_order_id)]})

    def ndr_action(self, awb: str, action: str, comment: str) -> None:
        self._call("POST", f"/ndr/{awb}/action", json={"action": action, "comments": comment})


def parse_activity(a: dict[str, Any]) -> TrackPoint | None:
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d %m %Y %H:%M:%S", "%d-%m-%Y %H:%M:%S"):
        try:
            when = datetime.strptime(str(a.get("date", "")), fmt).replace(tzinfo=IST)
            break
        except ValueError:
            continue
    else:
        return None
    return TrackPoint(status=str(a.get("sr-status-label") or a.get("status") or a.get("activity") or "")[:80], occurred_at=when,
                      location=str(a.get("location") or "")[:160], description=str(a.get("activity") or "")[:300])


PROVIDERS: dict[str, ShippingProvider] = {"shiprocket": Shiprocket()}


def configured(code: str) -> bool:
    return code == "shiprocket" and bool(config.shiprocket_email and config.shiprocket_password)
