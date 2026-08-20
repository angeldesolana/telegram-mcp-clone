"""Entrypoint for the intentionally minimal Telegram read-only MCP."""

from telegram_mcp.runner import main
from telegram_mcp.tools import health_check, list_dialogs, list_folders, list_messages_since

__all__ = ["main", "health_check", "list_dialogs", "list_folders", "list_messages_since"]

if __name__ == "__main__":
    main()
