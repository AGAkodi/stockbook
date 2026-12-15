"""Owner team commands in chat: see the team, add a staff number, remove someone.

team                       -> list people and whether they've linked their chat
add Musa 0803 123 4567     -> add a staff member (also "add staff ...")
remove Musa                -> remove a staff member by name (also "remove staff ...")
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app import auth

_TEAM = {"team", "my team", "staff", "my staff", "workers"}
_ADD = re.compile(
    r"^/?add\s+(?:staff\s+|worker\s+)?(?P<name>[^\d+]+?)\s*[,:-]?\s*(?P<phone>\+?[\d][\d\s-]{8,})$",
    re.IGNORECASE,
)
_REMOVE = re.compile(r"^/?(?:remove|delete)\s+(?:staff\s+|worker\s+)?(?P<who>.+)$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class TeamCommand:
    action: str  # list | add | remove
    name: str = ""
    phone: str = ""


def parse_team_command(text: str | None) -> TeamCommand | None:
    t = " ".join((text or "").split()).strip(" .!")
    if t.lower().lstrip("/") in _TEAM:
        return TeamCommand("list")
    if m := _ADD.match(t):
        return TeamCommand("add", m["name"].strip(), m["phone"].strip())
    if m := _REMOVE.match(t):
        return TeamCommand("remove", m["who"].strip())
    return None


def _team_text(shop_name: str, members: list[auth.TeamMember]) -> str:
    lines = [f"{shop_name} team:"]
    for m in members:
        who = m.name or auth.mask_phone(m.phone)
        role = "owner" if m.role == "owner" else "staff"
        status = "linked" if m.linked else "not linked yet"
        lines.append(f"- {who} ({role}), {auth.mask_phone(m.phone)}, {status}")
    lines.append('\nAdd someone: "add Musa 0803 123 4567". Remove: "remove Musa".')
    return "\n".join(lines)


async def handle_team(
    session: AsyncSession,
    shop_id: uuid.UUID,
    shop_name: str,
    role: str,
    cmd: TeamCommand,
    now: datetime,
    chat_link: str = "",
) -> str:
    if role != "owner":
        return "Only the shop owner can change the team."
    if cmd.action == "list":
        return _team_text(shop_name, await auth.team(session, shop_id))
    if cmd.action == "add":
        try:
            member = await auth.add_staff(session, shop_id, cmd.name, cmd.phone, now)
        except auth.AuthError as err:
            await session.rollback()
            return err.message
        where = f" ({chat_link})" if chat_link else ""
        return (
            f"Added {member.name}, {auth.mask_phone(member.phone)}. Ask them to open "
            f"StockBook on Telegram{where} and tap 'Share my phone number'."
        )
    # remove: match a staff member by name, case-insensitive
    wanted = cmd.name.lower()
    matches = [
        m
        for m in await auth.team(session, shop_id)
        if m.role != "owner" and (m.name or "").lower() == wanted
    ]
    if not matches:
        return f'I can\'t find a staff member called {cmd.name}. Send "team" to see everyone.'
    if len(matches) > 1:
        return f"More than one person is called {cmd.name}. Remove them from the dashboard."
    try:
        name = await auth.remove_staff(session, shop_id, matches[0].id)
    except auth.AuthError as err:
        return err.message
    return f"Removed {name}. They can no longer send to {shop_name}."
