from pydantic import BaseModel, EmailStr, Field, validator
from typing import List, Optional
from datetime import datetime


# Базовые схемы
class BaseSchema(BaseModel):
    class Config:
        from_attributes = True


# Схемы пользователей
class UserBase(BaseSchema):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(..., min_length=6)
    
    @validator('password')
    def password_strength(cls, v):
        if len(v) < 6:
            raise ValueError('Пароль должен содержать минимум 6 символов')
        return v


class UserLogin(BaseSchema):
    username: str
    password: str


class UserResponse(UserBase):
    id: int
    is_active: bool
    created_at: datetime


class Token(BaseSchema):
    access_token: str
    token_type: str = "bearer"


# Схемы сессий
class SessionBase(BaseSchema):
    title: Optional[str] = Field(None, max_length=100)


class SessionCreate(SessionBase):
    pass


class SessionResponse(SessionBase):
    id: int
    session_id: str
    user_id: Optional[int]
    created_at: datetime
    message_count: int = 0


# Схемы сообщений
class MessageBase(BaseSchema):
    content: str = Field(..., min_length=1, max_length=1000)
    
    @validator('content')
    def content_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('Сообщение не может быть пустым')
        return v.strip()


class MessageCreate(MessageBase):
    pass


class MessageResponse(MessageBase):
    id: int
    session_id: int
    sender: str
    created_at: datetime


# Схемы для бота
class BotRequest(BaseSchema):
    message: str = Field(..., min_length=1, max_length=1000)


class BotResponse(BaseSchema):
    response: str


# Схемы для истории
class ChatHistory(BaseSchema):
    session: SessionResponse
    messages: List[MessageResponse]