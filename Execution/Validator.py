import re
from typing import Optional
from pydantic import BaseModel, Field, field_validator

class UserValidator(BaseModel):
    id: int = Field(..., description="Telegram User ID")
    chat_id: int = Field(..., description="Telegram Chat ID")
    username: Optional[str] = Field(None, max_length=32)
    fullname: str = Field(..., min_length=1, max_length=128)
    role: str = Field("customer", max_length=16)
    number: str = Field(..., description="Phone number in E.164 format")
    geo: str = Field(..., min_length=5, max_length=512, description="Delivery address")
    phone_hash: Optional[str] = Field(None, max_length=128)

    @field_validator("fullname", mode="before")
    @classmethod
    def sanitize_fullname(cls, val: str) -> str:
        if not isinstance(val, str):
            raise ValueError("Имя должно быть строкой")
        clean = re.sub(r"[<>&/\\'\"]", "", val)
        clean = " ".join(clean.split())
        if not clean:
            raise ValueError("Имя не должно быть пустым после очистки")
        return clean

    @field_validator("number")
    @classmethod
    def validate_phone_number(cls, val: str) -> str:
        clean = re.sub(r"[^\d+]", "", val)
        if clean.startswith("8"):
            clean = "+7" + clean[1:]
        elif clean.startswith("7"):
            clean = "+" + clean
            
        if not re.match(r"^\+\d{10,15}$", clean):
            raise ValueError("Некорректный формат телефона. Ожидается E.164 (например, +79991112233)")
        return clean

    @field_validator("role")
    @classmethod
    def validate_role(cls, val: str) -> str:
        allowed_roles = {"customer", "moderator", "admin"}
        if val not in allowed_roles:
            raise ValueError(f"Недопустимая роль. Доступные: {allowed_roles}")
        return val


class OrderItemValidator(BaseModel):
    id: Optional[int] = None
    order_id: int
    product_id: int
    quantity: int = Field(..., gt=0, lt=1000, description="Количество товара")
    price_at_purchase: float = Field(..., ge=0.0)


class ProductValidator(BaseModel):
    id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=128)
    quantity: int = Field(..., ge=0, description="Остаток на складе")
    description: str = Field(..., max_length=1024)
    media_url: str = Field(..., max_length=512)
    price: float = Field(..., gt=0.0)
    price_delivery: float = Field(..., ge=0.0)
    discount: float = Field(0.0, ge=0.0, le=100.0, description="Скидка в процентах")

    @field_validator("media_url")
    @classmethod
    def validate_url(cls, val: str) -> str:
        if not (val.startswith("http://") or val.startswith("https://") or val.startswith("tg://")):
            raise ValueError("URL медиа должен начинаться с http://, https:// или tg://")
        return val
