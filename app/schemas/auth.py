import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    # bcrypt only uses the first 72 bytes, so cap it
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(default="", max_length=120)
    # Name of the first workspace; defaults to "<name>'s Workspace"
    org_name: str | None = Field(default=None, min_length=2, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
