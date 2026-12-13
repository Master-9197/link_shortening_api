from datetime import timedelta

from authx import AuthX, AuthXConfig
from fastapi import HTTPException, Request, status
from passlib.context import CryptContext
from sqlalchemy import select

from app.core.config import settings
from app.core.oauth_settings import oauth
from app.db.database import new_session
from app.models.tables import OauthAccounts, Users
from app.schemas.user import UserBase, UserCreate

pass_mngr = CryptContext(schemes=["bcrypt"], deprecated="auto")


config = AuthXConfig()
config.JWT_SECRET_KEY = settings.JWT_SECRET_KEY
config.JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=60)
config.JWT_ACCESS_COOKIE_NAME = "access_token_cookie"
config.JWT_TOKEN_LOCATION = ["cookies"]
auth = AuthX(config=config)

AuthRequired = auth.access_token_required


class AuthService:
    @classmethod
    async def add_user(cls, user_data: UserCreate):
        async with new_session() as session:
            # Получаем модель данных пользователя
            user_info = user_data.model_dump()

            # Поулчаем хэш пароля
            hashed_password = pass_mngr.hash(user_data.password)

            # Сохраняем хэш пароля
            user_info["hashed_password"] = hashed_password

            # Удаляем поле пароля, т.к. оно не хранится
            user_info.pop("password")

            # Создаем запись в бд
            user = Users(**user_info)

            # Закидываем запись в бд
            session.add(user)

            await session.flush()

            # Сохраняем изменения в бд
            await session.commit()

            return user.id

    @classmethod
    async def verify_user(cls, user_data: UserBase) -> str:
        """Возвращает JWT токен"""
        async with new_session() as session:
            result = await session.execute(
                select(Users.hashed_password, Users.id).filter_by(login=user_data.login)
            )
            user = result.first()

            if user is None or user[0] is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
                )

            hashed_password, user_id = user

            if not pass_mngr.verify(user_data.password, hashed_password):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                )

            return auth.create_access_token(uid=str(user_id))
        
    @classmethod
    async def verify_credentials(cls, login: str, password: str) -> Users | None:
        async with new_session() as session:
            result = await session.execute(
                select(Users).filter_by(login=login)
            )
            user = result.scalars().first()

            if user is None:
                return None

            if not pass_mngr.verify(password, user.hashed_password):
                return None

            return user


    @classmethod
    async def google_login(cls, request: Request):
        return await oauth.google.authorize_redirect(
            request, redirect_uri=settings.GOOGLE_REDIRECT_URI
        )

    @classmethod
    async def handle_google_callback(cls, request: Request):
        token = await oauth.google.authorize_access_token(request)
        return token
    

class OAuthService:
    @classmethod
    async def authenticate(
        cls,
        provider: str,
        provider_user_id: str,
        email: str,
        name: str,  
    ):
        async with new_session() as session:
            result = await session.execute(
                select(Users.id).filter_by(login=email)
            )
            user = result.first()

            if user:
                user_id = user[0]
            else:
                new_user = Users(username=name, login=email, hashed_password=None)
                session.add(new_user)
                await session.flush()
                user_id = new_user.id

                new_oauth_account = OauthAccounts(
                    uid=user_id,
                    provider=provider,
                    provider_user_id=provider_user_id
                )
                session.add(new_oauth_account)


            await session.commit()
            return auth.create_access_token(uid=str(user_id))
