from pydantic import BaseModel
from typing import Optional

class LoginUserModel(BaseModel):
    email: str
    password: str
    

class UpdateCreateUserModel(BaseModel):
    id: Optional[str] = None
    name: str
    lastname: str
    email: str
    password: Optional[str] = None
    role: str
    status: int

class RegisterUserModel(BaseModel):
    name: str
    lastname: str
    email: str
    password: str
    role: str = "user"
    status: int = 1