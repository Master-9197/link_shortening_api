from datetime import timedelta

from authx import AuthX, AuthXConfig
from fastapi import HTTPException, status
from passlib.context import CryptContext
from sqlalchemy import select

from app.db.config import settings
from app.db.database import new_session
from app.models.tables import Users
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

            if not user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
                )

            hashed_password, user_id = user

            if not pass_mngr.verify(user_data.password, hashed_password):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                )

            return auth.create_access_token(uid=str(user_id))
