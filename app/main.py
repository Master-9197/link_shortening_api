import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

from app.admin.auth import AdminAuth
from app.admin.setup import setup_admin
from app.api.authorization import router as auth_router
from app.api.links import router as links_router
from app.core.config import settings
from app.db.database import engine, run_redis

format_logging = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format=format_logging)



@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_redis()
    logger.info("Database reloaded!")
    yield
    logger.info("Shutting down")

app = FastAPI(lifespan=lifespan, title="Link Shortening API")

auth_backend = AdminAuth(secret_key=settings.ADMIN_SECRET_KEY)
setup_admin(app, engine, auth_backend=auth_backend)



@app.get("/admin", include_in_schema=False)
async def admin_redirect():
    return RedirectResponse(url="/admin/")

app.include_router(auth_router)
app.include_router(links_router)




app.add_middleware(
    SessionMiddleware,
    secret_key=settings.SESSION_SECRET_KEY,
    same_site="lax",
    max_age=600,
    https_only=False,
)