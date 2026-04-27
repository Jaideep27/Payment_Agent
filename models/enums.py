from enum import Enum


class Stage(Enum):
    GREETING = "greeting"
    IDENTITY_VERIFICATION = "identity_verification"
    PAYMENT = "payment"
    COMPLETED = "completed"
    LOCKED = "locked"
    CLOSED = "closed"


class FactorType(Enum):
    DOB = "dob"
    AADHAAR_LAST4 = "aadhaar_last4"
    PINCODE = "pincode"


class PaymentStatus(Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"


class AgentType(Enum):
    CONVERSATION = "conversation"
    VERIFICATION = "verification"
    PAYMENT = "payment"
    COMPLIANCE = "compliance"
    RECOVERY = "recovery"
