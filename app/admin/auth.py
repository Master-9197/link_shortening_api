
from fastapi import Request
from sqladmin.authentication import AuthenticationBackend

from app.db.database import new_session
from app.models.tables import Users
from app.services.auth import AuthService


class AdminAuth(AuthenticationBackend):
    def __init__(self, secret_key: str):
        super().__init__(secret_key)
        self.middlewares = []
        
    async def login(self, request: Request) -> bool:
        form = await request.form()
        login = form.get("username")
        password = form.get("password")
        user = await AuthService.verify_credentials(login, password)
        
        
        if user is None or not user.is_admin:
            return False
        
        request.session["user_id"] = user.id
        
        return True

    async def logout(self, request: Request) -> bool:
        request.session.clear()
        return True

    async def authenticate(self, request: Request) -> bool:
        user_id = request.session.get("user_id")
        
        if user_id is None:
            return False

        async with new_session() as session:
            user = await session.get(Users, user_id)
            print("Access granted:", user and user.is_admin)
            return bool(user and user.is_admin)