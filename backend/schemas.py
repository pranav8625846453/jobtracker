from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)

class JobCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=100)
    job_title: str = Field(min_length=2, max_length=100)
    location: str = Field(min_length=2, max_length=100)
    salary: int = Field(ge=0, description="Salary must be zero or greater")
    status: Literal["Applied", "Interview", "Selected", "Rejected"] = "Applied"


class JobResponse(BaseModel):
    id: int
    company_name: str
    job_title: str
    location: str
    salary: int
    status: str

    model_config = ConfigDict(from_attributes=True)


class JobPatch(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=100)
    job_title: str | None = Field(default=None, min_length=2, max_length=100)
    location: str | None = Field(default=None, min_length=2, max_length=100)
    salary: int | None = Field(default=None, ge=0)
    status: Literal["Applied", "Interview", "Selected", "Rejected"] | None = None