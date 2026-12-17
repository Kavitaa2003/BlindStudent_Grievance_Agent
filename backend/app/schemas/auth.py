from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    department: str | None = None
    isBlindOrVisuallyImpaired: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class AccessibilitySettings(BaseModel):
    speechToText: bool = True
    textToSpeech: bool = True
    autoSpeak: bool = True
    speechRate: float = 1.0
    highContrast: bool = False
    largeText: bool = False
    reducedMotion: bool = False
