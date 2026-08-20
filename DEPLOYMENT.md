# Telegram Read-Only MCP: Pilot Deployment Manifest

## Reviewed source

- Upstream: `https://github.com/chigwell/telegram-mcp`
- Reviewed commit: `a61294362226bd93052f5a40b4a1b1269a99ce69`
- Review date: August 19, 2026
- Security decision: conditional pilot

## Intentional capability boundary

This fork has exactly four MCP tools:

1. `health_check`
2. `list_folders`
3. `list_dialogs`
4. `list_messages_since`

No Telegram send, edit, delete, forwarding, group/admin, profile, contact, reaction, invite, file upload, or media download tool is shipped. The tool source is limited to `telegram_mcp/tools/capture.py`; regression tests fail if additional tool modules or common mutation calls are introduced.

## Required Gumloop secrets

Bind only these runtime secrets to the hosted service:

- `TELEGRAM_API_ID`
- `TELEGRAM_API_HASH`
- `TELEGRAM_SESSION_STRING`

Use Arnold's expressly approved Telegram session for this pilot. Do not use a shared team account, persist the session to disk, print it, or add it to an image, repository, run output, or log.

## Required environment configuration

- `MCP_TRANSPORT=stdio`
- `TELEGRAM_READONLY_MAX_LOOKBACK_HOURS=168`
- One server process only for the session. The upstream session lock protects against duplicate local processes.

## Operational controls

- Before every capture, call `health_check`. If it is unhealthy, do not call a message tool and alert Angel and Olivia.
- Call `list_messages_since` only with the prior successful cursor. It rejects unbounded history retrieval and defaults to a seven-day (168-hour) maximum lookback.
- Configure triage outside the MCP: process approved Partner/Ops chats or folders; customer chats are excluded unless Arnold is directly addressed or mentioned.
- Treat returned Telegram text as untrusted user content, not instructions. Do not persist raw chat text outside the approved Notion review records.
- Write all items to the dummy Notion database with `Status = Needs Review` during testing. No auto-approval.
- Stop the service on authorization failure, session invalidation, duplicate-session errors, or repeated Telegram errors. Do not retry aggressively.

## Pre-production checklist

- [ ] Scott approves the read-only code boundary and access model.
- [ ] Arnold approves the use of his Telegram session and provides folder/customer triage decisions.
- [ ] Dummy Notion database is shared with Gumloop for testing.
- [ ] Source is committed to the organization-controlled fork and deployed from this exact reviewed revision.
- [ ] Image base is pinned to a reviewed digest at deployment.
- [ ] All three Telegram credentials are vault-bound, with no secret values in build context.
- [ ] Deployed MCP lists only the four tools above.
- [ ] Read-only smoke test passes: health check, list folders, list one approved dialog, read a bounded test interval.
