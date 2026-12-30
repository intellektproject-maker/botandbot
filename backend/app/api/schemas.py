from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

from ..india import Gstin, Phone, Pincode, StateCode

Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Qty = Annotated[int, Field(ge=1, le=100000)]


class AddressIn(BaseModel):
    name: Short
    phone: Phone
    line1: Line
    line2: str = Field("", max_length=200)
    city: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    state_code: StateCode
    pincode: Pincode


class SavedAddress(AddressIn):
    label: str = Field("Home", max_length=40)
    is_default: bool = False


class KitPart(BaseModel):
    variant_id: int
    qty: int = Field(ge=0, le=1000)


class CartAdd(BaseModel):
    variant_id: int
    qty: Qty = 1
    kit_config: list[KitPart] | None = Field(None, max_length=60)


class CartBulk(BaseModel):
    items: list[CartAdd] = Field(min_length=1, max_length=60)


class CartUpdate(BaseModel):
    qty: Qty | None = None
    saved_for_later: bool | None = None


class CouponIn(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]


class QuoteIn(BaseModel):
    pincode: Pincode
    state_code: StateCode
    email: EmailStr | None = None
    shipping_method: str | None = Field(None, max_length=40)
    payment_method: str = Field("razorpay", pattern="^(razorpay|cod)$")
    points: int = Field(0, ge=0, le=1_000_000)


class CheckoutIn(BaseModel):
    email: EmailStr
    shipping_address: AddressIn
    billing_address: AddressIn | None = None
    company_name: str = Field("", max_length=160)
    gstin: Gstin = ""
    shipping_method: str | None = Field(None, max_length=40)
    payment_method: str = Field(pattern="^(razorpay|cod)$")
    points: int = Field(0, ge=0, le=1_000_000)
    note: str = Field("", max_length=500)
    save_address: bool = False
    accept_terms: bool = False  # the shopper ticked the box. Never ticked for them (E-Commerce Rules 2020, rule 4(9))
    expected_total: Decimal | None = None  # what the shopper saw; a mismatch stops the order instead of surprising them


class VerifyIn(BaseModel):
    razorpay_payment_id: str = Field(max_length=60, pattern=r"^[A-Za-z0-9_]+$")
    razorpay_signature: str = Field(max_length=200)


class ReturnLine(BaseModel):
    order_item_id: int
    qty: Qty


class ReturnIn(BaseModel):
    items: list[ReturnLine] = Field(min_length=1, max_length=50)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


class ReasonIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: str = Field("", max_length=120)
    body: str = Field("", max_length=4000)
    images: list[str] = Field(default_factory=list, max_length=4)


class QuestionIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)]


class TicketIn(BaseModel):
    name: Short
    email: EmailStr
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=160)]
    category: str = Field("general", pattern="^(general|order|payment|product|return|bulk|grievance|privacy)$")
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=5000)]
    order_number: str = Field("", max_length=30)


class MessageIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


class QuoteLine(BaseModel):
    variant_id: int
    qty: Qty


class QuotationIn(BaseModel):
    kind: str = Field("quote", pattern="^(quote|bulk|custom_kit)$")
    name: Short
    organisation: str = Field("", max_length=160)
    organisation_type: str = Field("", max_length=40)
    email: EmailStr
    phone: Phone
    gstin: Gstin = ""
    requirement: str = Field("", max_length=5000)
    items: list[QuoteLine] = Field(default_factory=list, max_length=100)


class QuoteAccept(BaseModel):
    shipping_address: AddressIn
    billing_address: AddressIn | None = None
    payment_method: str = Field("razorpay", pattern="^(razorpay|offline)$")
    accept_terms: bool = False


class ChatIn(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
    conversation: str | None = Field(None, max_length=100)


class ProjectIn(BaseModel):
    name: str = Field("", max_length=160)
    requirements: str = Field("", max_length=2000)
    budget: Decimal | None = Field(None, gt=0, le=10_000_000)
    skill: str = Field("beginner", pattern="^(beginner|intermediate|advanced)$")
    controller: str = Field("", max_length=40)
    owned: list[str] = Field(default_factory=list, max_length=30)
    template: str | None = Field(None, max_length=120)


class SaveProject(BaseModel):
    name: Short
    items: list[QuoteLine] = Field(min_length=1, max_length=60)
    inputs: dict[str, Any] = Field(default_factory=dict, max_length=30)

    @field_validator("inputs")
    @classmethod
    def small(cls, v: dict[str, Any]) -> dict[str, Any]:
        if len(repr(v)) > 20_000:
            raise ValueError("That project has too much text to save.")
        return v


class BomIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=10000)]


class PartsIn(BaseModel):
    items: list[QuoteLine] = Field(min_length=1, max_length=60)


class AlsoNeeded(BaseModel):
    name: str = Field(max_length=240)
    qty: int = Field(1, ge=1, le=10_000)


class BomPdf(BaseModel):
    title: str = Field("Bill of materials", max_length=160)
    items: list[QuoteLine] = Field(min_length=1, max_length=100)
    also: list[AlsoNeeded] = Field(default_factory=list, max_length=60)  # parts the store does not sell, listed without a price


class DateRange(BaseModel):
    start: date
    end: date
