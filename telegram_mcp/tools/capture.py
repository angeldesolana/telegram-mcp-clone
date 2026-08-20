"""Minimal, read-only Telegram tools for the daily capture service.

This module intentionally contains no Telegram mutation operation. It exposes only
health and bounded read methods needed to find recent potential action items.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Union

from mcp.types import ToolAnnotations
from telethon import functions

from telegram_mcp.runtime import get_client, mcp

DEFAULT_MAX_LOOKBACK_HOURS = 168
MAX_MESSAGE_LIMIT = 500
MAX_DIALOG_LIMIT = 500


def _as_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _parse_utc_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("after_iso must be an ISO-8601 timestamp, e.g. 2026-08-19T05:00:00Z") from exc
    if parsed.tzinfo is None:
        raise ValueError("after_iso must include a UTC offset or Z suffix")
    return parsed.astimezone(timezone.utc)


def _maximum_lookback_hours() -> int:
    raw = os.getenv("TELEGRAM_READONLY_MAX_LOOKBACK_HOURS", str(DEFAULT_MAX_LOOKBACK_HOURS))
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_MAX_LOOKBACK_HOURS
    return max(1, min(value, 168))


def _require_recent_cursor(after_iso: str) -> datetime:
    cursor = _parse_utc_timestamp(after_iso)
    now = datetime.now(timezone.utc)
    if cursor > now + timedelta(minutes=5):
        raise ValueError("after_iso cannot be in the future")
    oldest_allowed = now - timedelta(hours=_maximum_lookback_hours())
    if cursor < oldest_allowed:
        raise ValueError(
            "after_iso exceeds the permitted lookback window. "
            "Run the daily capture promptly or explicitly increase TELEGRAM_READONLY_MAX_LOOKBACK_HOURS."
        )
    return cursor


@mcp.tool(
    annotations=ToolAnnotations(
        title="Telegram Login Health Check", readOnlyHint=True, idempotentHint=True
    )
)
async def health_check(account: str | None = None) -> str:
    """Verify the configured session is authorized before any messages are read."""
    client = get_client(account)
    authorized = await client.is_user_authorized()
    if not authorized:
        return _as_json({"healthy": False, "reason": "telegram_session_not_authorized"})

    me = await client.get_me()
    return _as_json(
        {
            "healthy": True,
            "account_id": getattr(me, "id", None),
            "username": getattr(me, "username", None),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@mcp.tool(annotations=ToolAnnotations(title="List Telegram Folders", readOnlyHint=True))
async def list_folders(account: str | None = None) -> str:
    """List Telegram dialog folders so the automation can apply approved triage rules."""
    client = get_client(account)
    filters = await client(functions.messages.GetDialogFiltersRequest())
    folders = []
    for dialog_filter in filters:
        folder_id = getattr(dialog_filter, "id", None)
        title = getattr(dialog_filter, "title", None)
        if folder_id is not None:
            folders.append({"folder_id": folder_id, "title": str(title or "")})
    return _as_json({"folders": folders})


@mcp.tool(annotations=ToolAnnotations(title="List Telegram Dialogs", readOnlyHint=True))
async def list_dialogs(limit: int = 200, account: str | None = None) -> str:
    """List available chats and folder IDs for one-time triage configuration."""
    if not 1 <= limit <= MAX_DIALOG_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_DIALOG_LIMIT}")

    client = get_client(account)
    dialogs = []
    async for dialog in client.iter_dialogs(limit=limit):
        entity = dialog.entity
        dialogs.append(
            {
                "chat_id": dialog.id,
                "title": dialog.name,
                "folder_id": getattr(dialog, "folder_id", None),
                "is_user": bool(getattr(entity, "bot", False) is False and hasattr(entity, "first_name")),
                "is_group": bool(getattr(entity, "megagroup", False) or entity.__class__.__name__ == "Chat"),
                "is_channel": bool(getattr(entity, "broadcast", False)),
            }
        )
    return _as_json({"dialogs": dialogs})


@mcp.tool(annotations=ToolAnnotations(title="List Recent Telegram Messages", readOnlyHint=True))
async def list_messages_since(
    chat_id: Union[int, str],
    after_iso: str,
    limit: int = 200,
    account: str | None = None,
) -> str:
    """Return text messages newer than a required, bounded UTC cursor.

    This endpoint intentionally excludes media download/upload, reactions, edits,
    deletions, sending, forwarding, and every other Telegram mutation.
    """
    if not 1 <= limit <= MAX_MESSAGE_LIMIT:
        raise ValueError(f"limit must be between 1 and {MAX_MESSAGE_LIMIT}")
    cursor = _require_recent_cursor(after_iso)

    client = get_client(account)
    entity = await client.get_entity(chat_id)
    messages = []
    async for message in client.iter_messages(entity, limit=limit):
        message_date = getattr(message, "date", None)
        if message_date is None:
            continue
        if message_date.tzinfo is None:
            message_date = message_date.replace(tzinfo=timezone.utc)
        message_date = message_date.astimezone(timezone.utc)
        if message_date <= cursor:
            break
        text = getattr(message, "message", None)
        if not text:
            continue
        messages.append(
            {
                "message_id": message.id,
                "date": message_date.isoformat(),
                "sender_id": getattr(message, "sender_id", None),
                "text": text,
                "mentioned": bool(getattr(message, "mentioned", False)),
                "reply_to_message_id": getattr(getattr(message, "reply_to", None), "reply_to_msg_id", None),
            }
        )

    messages.reverse()
    return _as_json(
        {
            "chat_id": str(chat_id),
            "after_iso": cursor.isoformat(),
            "returned": len(messages),
            "messages": messages,
        }
    )
