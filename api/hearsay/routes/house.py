"""The first screen, the building, and "Delete everything"."""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select

from hearsay import events, limits
from hearsay.cast import trait_words
from hearsay.config import settings
from hearsay.db.session import Session
from hearsay.db.tables import Building, Character
from hearsay.routes.auth import COOKIE, CurrentUser, sign
from hearsay.world import create_user, delete_everything

router = APIRouter(prefix="/api")


class Start(BaseModel):
    over_18: bool


@router.post("/session", status_code=201)
async def start(body: Start, request: Request, response: Response) -> dict:
    if not body.over_18:
        raise HTTPException(403, "Hearsay is only for people aged 18 and over.")
    await limits.take("visit", request)
    async with Session.begin() as db:
        user = await create_user(db)
    await events.open_stream(user.id)
    response.set_cookie(
        COOKIE, sign(user.id), max_age=180 * 24 * 3600, httponly=True, samesite="lax", secure=settings.secure_cookie
    )
    return {"ok": True}


@router.get("/building")
async def building(user: CurrentUser) -> dict:
    async with Session() as db:
        house = await db.scalar(select(Building).where(Building.user_id == user.id))
        cast = await db.scalars(select(Character).where(Character.building_id == house.id).order_by(Character.flat))
        return {
            "name": house.name,
            "closed": user.closed_reason is not None,
            "characters": [
                {
                    "id": c.id,
                    "name": c.name,
                    "flat": c.flat,
                    "curtain": c.curtain,
                    "about": c.about,
                    "traits": trait_words(c.gossip, c.loyalty, c.honesty),
                }
                for c in cast
            ],
        }


@router.delete("/me", status_code=204)
async def delete_me(user: CurrentUser, response: Response) -> None:
    await delete_everything(user.id)
    response.delete_cookie(COOKIE)
