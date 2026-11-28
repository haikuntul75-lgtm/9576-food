from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field


MenuStatus = Literal["draft", "active", "completed", "archived"]


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str


class MenuItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    quantity: float = Field(..., gt=0)
    unit: str = Field(..., min_length=1, max_length=24)


class MenuItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    menu_id: int
    name: str
    quantity: float
    unit: str
    is_prepared: bool


class MenuCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    target_servings: int = Field(..., ge=1, le=200)


class MenuStatusUpdate(BaseModel):
    status: MenuStatus


class MenuResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    owner_id: int
    title: str
    target_servings: int
    status: str
    created_at: datetime
    items: list[MenuItemResponse] = []
class OrderCreate(BaseModel):
    menu_id: int = Field(..., gt=0)
    customer_name: str = Field(..., min_length=1, max_length=100)
    servings: int = Field(..., ge=1, le=100)
    note: str = Field(default="", max_length=255)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    menu_id: int
    menu_title: str | None = None
    customer_name: str
    servings: int
    note: str
    status: str
    created_at: datetime