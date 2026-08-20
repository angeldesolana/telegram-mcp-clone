"""Source-level regression tests for the non-negotiable read-only boundary."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "telegram_mcp" / "tools"

EXPECTED_TOOL_MODULES = {
    "__init__.py",
    "capture.py",
    "accounts.py",
    "chats.py",
    "contacts.py",
    "events.py",
    "folders.py",
    "groups.py",
    "media.py",
    "messages.py",
    "profile.py",
}
EXPECTED_TOOL_NAMES = {
    "health_check",
    "list_folders",
    "list_dialogs",
    "list_messages_since",
}
BANNED_TELEGRAM_MUTATIONS = (
    ".send_message(",
    ".edit_message(",
    ".delete_messages(",
    ".delete_dialog(",
    ".forward_messages(",
    ".send_file(",
    ".upload_file(",
    ".kick_participant(",
    ".edit_admin(",
    ".edit_profile(",
)


def test_only_capture_tool_module_is_shipped():
    assert {path.name for path in TOOLS.glob("*.py")} == EXPECTED_TOOL_MODULES


def test_only_approved_tools_are_registered_in_source():
    source = (TOOLS / "__init__.py").read_text()
    for tool_name in EXPECTED_TOOL_NAMES:
        assert tool_name in source


def test_retained_source_has_no_telegram_mutation_calls():
    retained_source = "\n".join(
        path.read_text(errors="ignore")
        for path in (ROOT / "telegram_mcp").rglob("*.py")
    )
    for forbidden in BANNED_TELEGRAM_MUTATIONS:
        assert forbidden not in retained_source


def test_legacy_tool_modules_are_inert():
    for path in TOOLS.glob("*.py"):
        if path.name in {"__init__.py", "capture.py"}:
            continue
        source = path.read_text()
        assert "@mcp.tool" not in source
        assert "async def " not in source
