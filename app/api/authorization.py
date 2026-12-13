import logging

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.schemas.user import AddUserResponce, LoginResponce, UserBase, UserCreate
from app.services.auth import AuthService, OAuthService, config

router = APIRouter(tags=["Авторизация"])
logger = logging.getLogger(__name__)

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def add_user(user_data: UserCreate) -> AddUserResponce:
    try:
        user_id = await AuthService.add_user(user_data)
        return JSONResponse(status_code=201, content={"user_id": user_id})
    except IntegrityError:
        # Ошибка, которую отправляет база данных, о том, что это значение
        # не уникально, т.е. логин должен быть в базе один
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This login is already in use"
        )


@router.post("/login", status_code=status.HTTP_200_OK)
async def verify(user_data: UserBase, response: Response) -> LoginResponce:
    token = await AuthService.verify_user(user_data)
    response.set_cookie(
        key=config.JWT_ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=config.JWT_ACCESS_TOKEN_EXPIRES.seconds
    )
    return {"message": "Login successful"}


@router.get("/auth/google/login")
async def google_auth(request: Request):
    return await AuthService.google_login(request)


@router.get("/auth/google/callback")
async def google_callback(request: Request, response: Response):
    try:
        token = await AuthService.handle_google_callback(request)
        user_info = token["userinfo"]
        access_token = await OAuthService.authenticate(
            provider="google",
            provider_user_id=user_info["sub"],
            email=user_info["email"],
            name=user_info["name"]
        )
        response.set_cookie(
            key=config.JWT_ACCESS_COOKIE_NAME,
            value=access_token,
            httponly=True,
            secure=True,
            samesite="lax",
            max_age=config.JWT_ACCESS_TOKEN_EXPIRES.seconds
        )
    except OAuthError as exc:
        logger.error(
            "Google OAuth failed: %s (%s)",
            exc.error,
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google authorization failed",
        ) from exc

    return {"access_token": access_token}
