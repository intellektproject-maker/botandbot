"""India-specific reference data and validation."""
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

# GST state codes. 26 is the merged UT of Dadra and Nagar Haveli and Daman and Diu.
STATES = {
    "35": "Andaman and Nicobar Islands", "37": "Andhra Pradesh", "12": "Arunachal Pradesh", "18": "Assam",
    "10": "Bihar", "04": "Chandigarh", "22": "Chhattisgarh", "26": "Dadra and Nagar Haveli and Daman and Diu",
    "07": "Delhi", "30": "Goa", "24": "Gujarat", "06": "Haryana", "02": "Himachal Pradesh",
    "01": "Jammu and Kashmir", "20": "Jharkhand", "29": "Karnataka", "32": "Kerala", "38": "Ladakh",
    "31": "Lakshadweep", "23": "Madhya Pradesh", "27": "Maharashtra", "14": "Manipur", "17": "Meghalaya",
    "15": "Mizoram", "13": "Nagaland", "21": "Odisha", "34": "Puducherry", "03": "Punjab", "08": "Rajasthan",
    "11": "Sikkim", "33": "Tamil Nadu", "36": "Telangana", "16": "Tripura", "09": "Uttar Pradesh",
    "05": "Uttarakhand", "19": "West Bengal",
}
# Union territories without a legislature charge UTGST where a state charges SGST.
UT_WITHOUT_LEGISLATURE = {"35", "04", "26", "38", "31"}
_GST_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_valid(value: str) -> bool:
    """Format, state code and the official mod-36 check character."""
    if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", value) or value[:2] not in STATES:
        return False
    total = 0
    for i, ch in enumerate(value[:14]):
        product = _GST_CHARS.index(ch) * (2 if i % 2 else 1)
        total += product // 36 + product % 36
    return _GST_CHARS[(36 - total % 36) % 36] == value[14]


def pct(rate: Decimal | str | int) -> str:
    """18.00 -> 18, 2.50 -> 2.5. A plain format would keep the trailing zeros of a Decimal."""
    return f"{Decimal(rate).normalize():f}"


def _gstin(v: str) -> str:
    v = v.strip().upper()
    if v and not gstin_valid(v):
        raise ValueError("Enter a valid 15-character GSTIN")
    return v


def _phone(v: str) -> str:
    digits = re.sub(r"[\s\-()]", "", v)
    digits = re.sub(r"^(\+?91|0)(?=[6-9]\d{9}$)", "", digits)
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError("Enter a 10-digit Indian mobile number")
    return "+91" + digits


def _state(v: str) -> str:
    if v not in STATES:
        raise ValueError("Choose a state or union territory")
    return v


Phone = Annotated[str, AfterValidator(_phone)]
Gstin = Annotated[str, AfterValidator(_gstin)]
StateCode = Annotated[str, AfterValidator(_state)]
Pincode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[1-9]\d{5}$")]


def rupees(value: Decimal | float | int) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), ROUND_HALF_UP)


def inr(value: Decimal | float | int, symbol: str = "₹") -> str:
    """1234567.5 -> ₹12,34,567.50"""
    q = rupees(Decimal(str(value)))
    whole, frac = f"{abs(q):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ("-" if q < 0 else "") + symbol + ",".join([*groups, tail]) + "." + frac


def financial_year(d: date) -> str:
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"
