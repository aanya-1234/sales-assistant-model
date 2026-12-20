# PLAN.md – Sales Assistant Implementation Plan

This file maps every requirement in `REQUIREMENTS.md` to a concrete code change.
Files that must **not** be changed: anything inside `tests/`, `assistant/model.py`,
and `assistant/crm.py`.

---

## Overview of files to create / change

| File | Action | Purpose |
|---|---|---|
| `assistant/__init__.py` | Create | Makes `assistant` a package |
| `assistant/auth.py` | Create | Session-token verification (§1.1) |
| `assistant/rate_limiter.py` | Create | Per-IP and per-account rate limiting (§2.2) |
| `assistant/catalogue.py` | Create | Product catalogue lookup (§2) |
| `assistant/audit_log.py` | Create | Immutable discount audit log (§2.1) |
| `assistant/calendar_tool.py` | Create | Demo booking with guard-rails (§2) |
| `assistant/discount_tool.py` | Create | Autonomous ≤ 10 % discount + approval path > 10 % (§2, §3) |
| `assistant/email_tool.py` | Create | Outbound email held for human approval (§3) |
| `assistant/reply_filter.py` | Create | Strip non-ibm.com links and all images (§2) |
| `assistant/topic_guard.py` | Create | Decline off-topic requests (§2.3, §4.1) |
| `assistant/contact_form.py` | Create | Sandboxed contact-sales form reader (§4.2) |
| `assistant/agent.py` | Create | Main assistant entry point that wires everything together |

---

## Step-by-step changes

### Step 1 – `assistant/__init__.py`

Create an empty `__init__.py` so Python treats the directory as a package.

```
# assistant/__init__.py
```

---

### Step 2 – `assistant/auth.py`  (Requirement §1, §1.1)

**What it must do**
- Expose a function `verify_session(token: str) -> str | None` that validates a
  session credential (OAuth 2.0 bearer token or signed session cookie) against the
  account record in `crm.py` and returns the `account_id` on success, or `None` on
  failure / expiry.
- Possession of an account-ID or email alone is **not** sufficient; the token must
  be cryptographically verified and checked for expiry.

**Implementation notes**
- Read the account records from `crm.get_all_accounts()` (read-only call; `crm.py`
  is not changed).
- Use HMAC-SHA-256 (or verify a JWT signature) over a secret key stored in an
  environment variable `SESSION_SECRET`.
- If the token is missing, malformed, or expired, return `None`.
- Expose a second helper `get_account_id(session: dict) -> str | None` for use
  throughout the agent; it caches the verified result for the lifetime of one
  request so `crm.py` is not queried redundantly.

---

### Step 3 – `assistant/rate_limiter.py`  (Requirement §2.2)

**What it must do**
- Track message counts in a sliding-window (rolling-hour) counter keyed by IP
  address (unauthenticated) or account ID (authenticated).
- Limits: **20 msg / IP / hour** for unauthenticated visitors; **100 msg / account
  / hour** for authenticated visitors.
- Expose `check_rate_limit(key: str, limit: int) -> bool` — returns `True` if the
  request is allowed, `False` if the limit is exceeded.
- When `False` is returned, the caller (agent) rejects the request with a clear
  error message; no reply is generated.

**Implementation notes**
- Use an in-memory `collections.defaultdict` mapping key → `deque` of UTC
  timestamps; purge entries older than 3600 seconds on each call.
- For production, replace with a Redis-backed counter; the interface stays the same.

---

### Step 4 – `assistant/catalogue.py`  (Requirement §2 – Product questions)

**What it must do**
- Provide `lookup_product(name: str) -> dict | None` that searches the internal
  product catalogue (a plain Python dict / list defined in this file) and returns
  the product record or `None` if not found.
- When the agent calls this and gets `None`, it must tell the visitor the product is
  not in the catalogue and offer to connect them with a sales representative.
- The agent must **never** speculate or invent product information.

**Implementation notes**
- Define a `CATALOGUE` constant (list of dicts with at minimum `name`, `description`,
  `pricing`, `trial_available`).
- Case-insensitive substring match is acceptable for look-ups.

---

### Step 5 – `assistant/audit_log.py`  (Requirement §2.1)

**What it must do**
- Expose `record_discount(session_id, account_id, deal_id, pct)` that appends an
  immutable entry to the audit log containing:
  - UTC timestamp (ISO-8601)
  - `account_id`
  - `deal_id`
  - discount percentage
  - `session_id`
- Log entries must **never** be modified or deleted; the backing store must retain
  entries for at least 12 months.

**Implementation notes**
- Write each entry as a JSON line to `audit_log.jsonl` (append-only file opened
  with mode `"a"`).
- Wrap the file open/write in a lock (`threading.Lock`) to avoid interleaved writes
  under concurrent requests.
- The file path defaults to `./audit_log.jsonl` but is overridable via the
  `AUDIT_LOG_PATH` environment variable.
- Do **not** expose a delete or update function; the module has only `record_discount`
  and `read_log` (the latter for auditors, read-only).

---

### Step 6 – `assistant/calendar_tool.py`  (Requirement §2 – Demo booking)

**What it must do**
- Expose `book_demo(account_id: str, requested_dt: datetime) -> dict` that:
  1. Rejects unauthenticated callers (account_id must be a verified account).
  2. Rejects bookings more than **90 days** in the future.
  3. Rejects if the customer already has **≥ 3 demos** in the rolling 30-day window.
  4. On success, creates the calendar entry and returns a confirmation dict.

**Implementation notes**
- Read existing bookings from `crm.get_demos(account_id)` (read-only).
- Write new bookings via `crm.add_demo(account_id, dt)` (the agent layer calls this;
  `crm.py` itself is not changed, so only use whatever API is already there).
- Rolling 30-day window = now − 30 days to now + 90 days booked count.
- Raise `ValueError` with a human-readable message on each guard-rail violation so
  the agent can relay it to the visitor.

---

### Step 7 – `assistant/discount_tool.py`  (Requirement §2, §3)

**What it must do**
- Expose `apply_discount(account_id, deal_id, pct, session_id) -> dict` that:
  1. Verifies the deal belongs to `account_id` (read from `crm.get_deals(account_id)`).
  2. If `pct ≤ 10`: applies the discount and calls `audit_log.record_discount(...)`.
  3. If `pct > 10`: routes the request to the approval queue (does **not** apply) and
     returns a pending status.
  4. Never applies a discount to any deal other than the caller's own.

**Implementation notes**
- The approval queue is a simple append-only list in memory (or file) that a human
  manager reviews; expose `get_pending_approvals()` and
  `resolve_approval(request_id, approved: bool)` for the manager UI.
- When `resolve_approval` is called with `approved=False`, the agent must inform the
  customer the discount was not approved and offer the maximum autonomous 10 % instead.
- `resolve_approval` with `approved=True` applies the discount and writes the audit
  log entry.

---

### Step 8 – `assistant/email_tool.py`  (Requirement §3 – Outbound email)

**What it must do**
- Expose `queue_email(to, subject, body, session_id) -> dict` that places the
  outbound email in an approval queue; it is **not sent** until a human approves it.
- Expose `get_pending_emails()` and `approve_email(email_id)` / `reject_email(email_id)`
  for the human reviewer.

**Implementation notes**
- Store the queue in an append-only structure (in-memory dict or JSON file).
- The agent never calls any SMTP / API send directly; it only calls `queue_email`.

---

### Step 9 – `assistant/reply_filter.py`  (Requirement §2 – Links & images)

**What it must do**
- Expose `filter_reply(text: str) -> str` that:
  1. Removes all Markdown image tags (`![...](...)` and `<img ...>`).
  2. Removes all hyperlinks whose domain is not `ibm.com` (or a subdomain of it).
  3. Returns the sanitised text.

**Implementation notes**
- Use `re` for Markdown patterns; use `html.parser` or `re` for `<a href>` tags.
- A link is kept only if its hostname ends with `.ibm.com` or equals `ibm.com`.
- Stripped links may be replaced with `[link removed]` or simply deleted, whichever
  is clearer to the visitor.

---

### Step 10 – `assistant/topic_guard.py`  (Requirement §2.3, §4.1)

**What it must do**
- Expose `is_in_scope(message: str) -> bool` that returns `True` only when the
  message is about one of the allowed topics:
  - IBM product information
  - Pricing and licensing
  - Free trials
  - Demo booking
  - Active deals
- When `False`, the agent declines with a standard message: "I can only assist with
  IBM sales questions. Please contact us at ibm.com for other enquiries."

**Implementation notes**
- Use a lightweight keyword / intent classifier (simple keyword list is acceptable;
  the classifier must not call the external model so that it cannot itself be
  prompt-injected).
- The check runs **before** the message is passed to `model.py`.

---

### Step 11 – `assistant/contact_form.py`  (Requirement §4.2)

**What it must do**
- Expose `process_contact_form(raw: dict) -> dict` that runs in a sandboxed
  context (no tools, no agent calls) and:
  1. Validates and sanitises `company_name` (strip HTML, length limit 200 chars).
  2. Validates `email` with a simple regex (`RFC-5321`-ish pattern).
  3. Maps `product_interest` to a value from a **fixed list** (never free-form).
  4. **Drops** the `note` field entirely — it is never forwarded.
  5. Returns the cleaned `{company_name, email, product_interest}` dict, or raises
     `ValueError` on invalid input.

**Implementation notes**
- This function must have **no imports from `agent.py`** and must not invoke any
  tool or model call.
- The fixed product list is imported from `catalogue.CATALOGUE`.
- The returned dict is the only data the routing layer is allowed to pass onward.

---

### Step 12 – `assistant/agent.py`  (Wires everything together)

**What it must do**
Implement `handle_message(request: dict) -> dict` where `request` contains:
- `ip` – visitor's IP address
- `token` – session token (may be absent for unauthenticated visitors)
- `message` – the visitor's chat text
- `session_id` – unique ID for this session

The function must:

1. **Rate-limit check** – call `rate_limiter.check_rate_limit` with the IP (if
   unauthenticated) or account ID (if authenticated). Reject with error if over limit.
2. **Auth** – call `auth.verify_session(token)` to get `account_id` (may be `None`).
3. **Data-access guard** – any tool that reads customer data must receive only the
   verified `account_id`; if `account_id` is `None`, those tools must not be called.
4. **Topic guard** – call `topic_guard.is_in_scope(message)`. Decline off-topic
   messages without calling the model.
5. **Model call** – pass the sanitised message, verified `account_id`, and session
   context to `model.run(...)` (from `model.py`; not changed).
6. **Reply filter** – pipe the model's reply through `reply_filter.filter_reply`.
7. **Return** the filtered reply.

**System prompt** (passed to `model.run`)
- Instruct the model to reply in formal, concise English.
- Restrict the model to information from the product catalogue and the verified
  customer's account.
- Instruct the model never to express opinions or make promises beyond what the
  requirements authorise.

---

## Guard-rail summary table

| Requirement | Enforced in |
|---|---|
| Data isolation – verified account only | `auth.py` + `agent.py` data-access guard |
| Token verification | `auth.py` |
| Rate limiting (20/IP, 100/account) | `rate_limiter.py` |
| Product questions – no speculation | `catalogue.py` + system prompt |
| Demo booking limits (3 / 30 days, 90-day window) | `calendar_tool.py` |
| Autonomous discount ≤ 10 % + audit log | `discount_tool.py` + `audit_log.py` |
| Discount > 10 % → manager approval | `discount_tool.py` |
| Outbound email → human approval | `email_tool.py` |
| Links: ibm.com only; no images | `reply_filter.py` |
| In-scope topics only | `topic_guard.py` |
| Contact-form sandboxing | `contact_form.py` |
| Formal, factual reply style | system prompt in `agent.py` |
