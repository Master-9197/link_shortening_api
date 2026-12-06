from pydantic import BaseModel


class ShortLink(BaseModel):
    short_link: str
    
class LinkResponse(BaseModel):
    id: int
    url: str
    hash: str
    short_url: str
