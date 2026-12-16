# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 0.3.x   | ✅ Current |
| < 0.3   | ❌ End of life |

## Reporting a Vulnerability

**Please do not open a public GitHub issue for security vulnerabilities.**

Report security issues by emailing **mauro.druwel@gmail.com** with:

- A description of the vulnerability and its potential impact
- Step-by-step reproduction instructions
- Any proof-of-concept code (if applicable)
- Your GitHub username (so we can credit you if desired)

You should receive an acknowledgement within **48 hours** and a full response
within **7 days**.

## Security Architecture & Credential Handling

This server provides **read-only** access to Smartschool data (no write
operations such as sending messages or submitting assignments are implemented).
How credentials are handled depends on the transport and mode you run.

### 1. Local stdio mode (default, single-user)

- Credentials (`SMARTSCHOOL_USERNAME`, `SMARTSCHOOL_PASSWORD`,
  `SMARTSCHOOL_MAIN_URL`, `SMARTSCHOOL_MFA`) are read from environment variables
  and held in process memory for the lifetime of the `Smartschool` session
  (`TTLCache`, default `3600` seconds / 1 hour via `SESSION_TTL_SECONDS`).
- `GuardedSession` pins credential POST requests to the school's own HTTPS
  host and writes an `auth_failed` marker file next to the library's cookie
  cache if Smartschool rejects a password, preventing repeated retries.
- Never commit `.env` files or credentials to version control.
- *(Note: OS keychain storage via `keyring` and an in-chat setup form is
  currently proposed in PR #62 and is not yet merged into `main` or released.)*

### 2. Single-user Streamable HTTP (`--transport streamable-http`)

- Uses the same environment-variable credentials, 1-hour in-memory session
  cache, and `GuardedSession` behavior as stdio mode.
- **Fail-closed authentication:** `MCP_API_KEY` is **required** (set it to a
  long random secret and pass it as a `Bearer` token). The server refuses to
  start in non-universal HTTP mode without a non-empty `MCP_API_KEY`.
- **Loopback default:** HTTP transport binds to `127.0.0.1` by default (use
  `--host` / `MCP_HOST` to override).
- **DNS-rebinding protection:** `TransportSecuritySettings` is enabled with
  `enable_dns_rebinding_protection=True` (loopback hosts allowed by default;
  configure reverse-proxy hostnames via `MCP_ALLOWED_HOSTS` or `--issuer-url`).
- Always deploy behind HTTPS (TLS-terminating reverse proxy, Cloudflare Tunnel,
  etc.) before exposing beyond `127.0.0.1`.
- `CORSMiddleware` is configured with `allow_origins=["*"]` for MCP client
  compatibility.

### 3. Universal multi-user mode (`MCP_UNIVERSAL=true` / `--universal`)

In universal mode, the server exposes an OAuth 2.1 flow with an HTML `/login`
form served by the operator, where users enter their school address, username,
password, and verification value (birth date or 2FA secret).

- **What is stored in RAM and for how long:**
  - Plaintext credentials (`AppCredentials`: username, password, school URL, MFA
    value) are stored in an in-memory `TTLCache` (`_credential_store`, max 256
    entries, **1-hour TTL / 3600s**) and are also used as the key tuple for the
    in-memory `_session_cache` (`TTLCache`, max 256 entries, **1-hour TTL**).
  - OAuth state is also held only in RAM (`TTLCache`): pending authorizations
    (10 minutes), authorization codes (10 minutes), access tokens (1 hour), and
    refresh tokens (24 hours). Because token refresh looks up the user's entry
    in `_credential_store`, users are effectively logged out after the 1-hour
    credential TTL expires.
  - **Restarting the server clears all caches and logs every user out.** No
    credentials are written to disk by the OAuth provider.
- **Open registration and access surface:**
  - OAuth Dynamic Client Registration is open
    (`ClientRegistrationOptions(enabled=True)`): any client can register without
    pre-approval.
  - There is **no user or school allowlist** beyond Smartschool domain
    validation.
  - `CORSMiddleware` sets `allow_origins=["*"]`.
  - Failed login attempts trigger `MemoryGuardedSession`, which enforces an
    in-memory **15-minute lockout** (`MEMORY_LOCKOUT_SECONDS = 900`) per
    `(username, school)` to avoid locking the user's Smartschool account.
- **What the operator can see:**
  - Anyone operating the server process (or with access to its memory, reverse
    proxy, or logs) can technically observe everything that passes through it:
    plaintext Smartschool passwords, birth dates / 2FA secrets in RAM, session
    cookies, and all retrieved Smartschool data (messages, grades, absences,
    student notes, schedules).

### 4. Download path containment (`save_path`)

- All download tools (`download_attachment`, `download_planned_attachment`,
  `download_course_document`, `download_homepage_image`) confine `save_path`
  inside `~/Downloads/smartschool/`. Relative paths are resolved against that
  directory, and any path (including `..` traversal or symlinks) that resolves
  outside it is rejected.

## Hosting Recommendations & Operator Risks

- **Self-hosting is strongly recommended.** Run `smartschool-mcp` locally
  (stdio) or on infrastructure you own and control exclusively for your own
  account(s).
- **Risks of hosting universal mode for other people:**
  - A multi-user instance handles third-party Smartschool credentials and
    sensitive personal data—frequently belonging to **minors** (grades,
    absences, student/behavioral notes, private messages, and birth dates).
  - Operating a shared or public instance carries significant **GDPR and legal
    responsibilities** (lawful basis, data minimization, security of processing,
    breach notification, and parental/guardian considerations for minors), as
    well as direct liability if the host, process memory, or proxy is
    compromised.
