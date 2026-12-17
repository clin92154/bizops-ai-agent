from fastapi import APIRouter, Depends
from .dependencies import get_auth_service, get_current_user
from .schemas import LoginRequest, TokenResponse, Principal

from app.core.errors import ErrorEnvelope

router = APIRouter(prefix="/auth", tags=["identity"], responses={401: {"model": ErrorEnvelope}})


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, service=Depends(get_auth_service)):
    return service.login(body.email, body.password)


@router.get("/me", response_model=Principal)
def me(user: Principal = Depends(get_current_user)):
    return user
