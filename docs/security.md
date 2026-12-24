# ApplyPilot Security Architecture & Controls

ApplyPilot handles sensitive candidate data, resumes, API keys, and OAuth tokens. The controls below govern credential handling, data isolation, automation safety, and operational telemetry.

## 1. Authentication & Transport Security
- **Password Hashing**: User passwords are hashed securely and never stored in plaintext or logged.
- **JWT Session Tokens**: Signed with `JWT_SECRET_KEY` (`HS256`, configurable `ACCESS_TOKEN_EXPIRE_MINUTES`). Protected routes resolve the authenticated user via `get_current_user` and verify resource ownership (`user_id == current_user.id`).
- **CORS & Cookies**: Strictly scoped via `CORS_ORIGINS`, `COOKIE_SECURE`, and `COOKIE_SAMESITE`.

## 2. Database & Object Storage Security
- **Neon SSL & Pooling**: Connections enforce `sslmode=require` with parameterized SQLAlchemy queries and transaction boundaries (`SessionLocal` + `try/rollback`). Credentials exist strictly in environment variables (never hardcoded).
- **Private Cloudflare R2 Storage**: Resumes and automation screenshots reside in private R2 buckets (`R2_BUCKET_NAME`), never as public URLs or large database blobs. Downloads require authenticated backend authorization and use time-limited presigned URLs (`R2_PRESIGNED_URL_TTL_SECONDS`, default `300` seconds).
- **User Isolation**: R2 object prefixes (`users/{user_id}/...`), database foreign-key filters, and per-user RAG FAISS namespaces enforce tenant isolation.

## 3. OAuth Token & Secret Protection
- **Gmail OAuth 2.0 Encryption (`backend/app/services/gmail_service.py`)**: Access and refresh tokens stored in Neon (`oauth_connections`) are encrypted at rest with symmetric **Fernet** encryption (`OAUTH_TOKEN_ENCRYPTION_KEY`, or SHA-256 derived from `JWT_SECRET_KEY` when omitted).
- **Secret Redaction (`backend/app/core/security_logging.py`)**:
  - `redact_sensitive_text()` scrubs `Bearer ...` headers, PostgreSQL credentials in URLs (`postgresql+psycopg://user:***@...`), Google OAuth tokens (`ya29.*`, `1//*`), and Google/Gemini API keys (`AIza*`).
  - `sanitize_metadata()` replaces sensitive keys (`password`, `hashed_password`, `token`, `access_token`, `refresh_token`, `secret`, `jwt_secret_key`, `gemini_api_key`, `r2_secret_access_key`, `google_client_secret`, `authorization`) with `[REDACTED]` before persisting monitoring events or unhandled API errors to Neon.

## 4. Playwright Automation & AI Guardrails
- **No Anti-Bot Evasion**: Automation adapters detect and immediately stop (`ACTION_REQUIRED`) on CAPTCHAs, OTP challenges, login gates, or anti-bot walls. ApplyPilot never attempts to solve, bypass, or evade protections.
- **No Unverified Submission Claims**: Clicking Submit does not mark an application `APPLIED`. Without credible confirmation evidence, the application becomes `SUBMISSION_UNKNOWN` and cannot be retried until manually checked by the user.
- **No Hallucinated Answers or Unverified Training**:
  - The RAG assistant retrieves grounded user chunks, displays supporting sources, and requires human input for missing facts or sensitive/legal/demographic/salary/sponsorship questions.
  - Recommendation feedback is stored in `recommendation_feedback` for offline auditing; models never auto-train on unverified feedback.
- **Safe Testing Distinction**: Automated test suites use `FakeResumeStorage`, `InMemorySession` (unless `RUN_LIVE_NEON_TESTS=1`), and local mock ATS servers (`tests/test_application_automation.py`, `tests/test_phase9_e2e_and_ops.py`) and never submit applications to real employers.
