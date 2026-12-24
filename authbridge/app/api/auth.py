from fastapi import APIRouter
from app.schemas.auth import RegisterRequest, RegisterResponse

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=RegisterResponse
)
async def register(user: RegisterRequest):

    print("Registration request received")
    print(user.name)
    print(user.email)

    return RegisterResponse(
        message="Registration request received successfully",
        email=user.email
    )