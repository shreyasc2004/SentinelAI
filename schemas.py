from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: str
    email: EmailStr
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class ErrorIngestSchema(BaseModel):
    error_type: str
    error_message: str
    stack_trace: str
    context_locals: str | None = None
    source_code_context: str | None = None
    recent_logs: str | None = None

class ErrorResponseSchema(BaseModel):
    id: str
    project_id: str
    error_type: str
    error_message: str
    stack_trace: str
    context_locals: str | None
    source_code_context: str | None
    recent_logs: str | None
    ai_explanation: Optional[str]
    ai_fix: Optional[str]
    status: str
    occurrences: int
    created_at: datetime
    last_seen_at: datetime

    class Config:
        from_attributes = True

class ErrorStatusUpdateSchema(BaseModel):
    status: str

class ProjectCreateSchema(BaseModel):
    name: str
    discord_webhook_url: Optional[str] = None

class ProjectUpdateSchema(BaseModel):
    discord_webhook_url: Optional[str] = None

class ProjectResponseSchema(BaseModel):
    id: str
    name: str
    api_key: str
    discord_webhook_url: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
