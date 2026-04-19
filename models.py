"""Pydantic-схемы."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class UserBase(BaseModel):
    username: str


class User(UserBase):
    password: str


class UserInDB(UserBase):
    hashed_password: str


class LoginJSON(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TodoCreate(BaseModel):
    title: str
    description: str


class TodoUpdate(BaseModel):
    title: str
    description: str
    completed: bool


class TodoOut(BaseModel):
    id: int
    title: str
    description: str
    completed: bool


RoleName = Literal["admin", "user", "guest"]


class TokenPayload(BaseModel):
    sub: str
    role: Optional[RoleName] = "guest"
