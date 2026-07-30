from pydantic import BaseModel


class UserResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: str
    department_id: str | None
