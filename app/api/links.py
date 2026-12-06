from fastapi import APIRouter, Depends, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import HttpUrl

from app.models.tables import Links
from app.schemas.links import LinkResponse, ShortLink
from app.services.link_shortening import LinkShorteningService

from .dependecies import get_current_user

router = APIRouter(tags=["Сокращение ссылок"])


@router.post("/api/short", status_code=status.HTTP_201_CREATED)
async def short_link(
    url: HttpUrl, user_id: int = Depends(get_current_user)
) -> ShortLink:

    link = await LinkShorteningService.short_link(url=str(url), user_id=user_id)
    data = {"short_link": link}
    return JSONResponse(status_code=201, content=data)


@router.get("/{link_hash}", status_code=status.HTTP_307_TEMPORARY_REDIRECT)
async def redirect_user(link_hash: str) -> RedirectResponse:
    url = await LinkShorteningService.get_link_from_hash(hash=link_hash)
    return RedirectResponse(url)

@router.delete("/{link_hash}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_link(link_hash: str, user_id: int = Depends(get_current_user)) -> JSONResponse:
    await LinkShorteningService.delete_link(hash=link_hash, user_id=user_id)
    return JSONResponse(status_code=204)

@router.get("/api/user/links", status_code=status.HTTP_200_OK, response_model=list[LinkResponse])
async def get_user_links(user_id: int = Depends(get_current_user)):
    return await LinkShorteningService.get_user_links(user_id=int(user_id))