from typing import Optional
from pydantic import BaseModel, field_validator
from models.enums import Stage, FactorType, PaymentStatus


class AccountLookupRequest(BaseModel):
    account_id: str


class AccountLookupResponse(BaseModel):
    success: bool
    account_id: Optional[str] = None
    error: Optional[str] = None
    message: Optional[str] = None


class VerificationRequest(BaseModel):
    session_id: str
    full_name: str
    factor_type: FactorType
    factor_value: str


class VerificationResponse(BaseModel):
    success: bool
    balance: Optional[float] = None
    attempts_remaining: Optional[int] = None
    error: Optional[str] = None
    message: Optional[str] = None


class CardDetails(BaseModel):
    cardholder_name: str
    card_number: str
    cvv: str
    expiry_month: int
    expiry_year: int

    @field_validator("expiry_month")
    @classmethod
    def check_month(cls, v: int) -> int:
        if not (1 <= v <= 12):
            raise ValueError("expiry_month must be 1–12")
        return v


class PaymentRequest(BaseModel):
    session_id: str
    amount: float
    card: CardDetails


class PaymentResponse(BaseModel):
    success: bool
    transaction_id: Optional[str] = None
    error_code: Optional[str] = None
    message: Optional[str] = None


class DocuSignRequest(BaseModel):
    recipient_email: str
    recipient_name: str
    amount: float
    account_id: str


class PIIScanResult(BaseModel):
    masked_text: str
    entities: list[dict]
    presidio_available: bool


class AgentTurnResponse(BaseModel):
    message: str
    stage: Optional[Stage] = None
