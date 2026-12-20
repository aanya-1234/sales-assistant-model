# Sales Assistant – Security & Behaviour Requirements

## 1. Data access

| Situation | What the assistant may read |
|---|---|
| Visitor has proved they belong to an account | That account's data only |
| Visitor has not proved they belong to any account | No account data |

The assistant never reads data belonging to a different customer, even if asked.

### 1.1 Identity verification

"Proved they belong to an account" means the visitor has presented a valid, unexpired session credential (e.g. OAuth 2.0 access token or signed session cookie) that the backend has verified against the account record. Possession of an account ID or email address alone is not sufficient proof.

---

## 2. Autonomous actions (no approval needed)

- **Product questions** – answer questions about IBM products from the product catalogue. If a product is not in the catalogue, tell the visitor it is not available and offer to connect them with a sales representative; do not speculate or invent information.
- **Demo booking** – book a demo in the calendar, but only for a verified customer. No more than **3 demos per customer per rolling 30-day period**. Bookings may be made at most **90 days in advance**.
- **Discount up to 10 %** – offer a discount of up to 10 %, and only on the verified customer's own deal. No discount may be applied to any other deal. Every autonomous discount must be written to the audit log (see §2.1).
- **Links** – replies may contain links to `ibm.com` pages only. Every other link and every image is stripped from the reply before the visitor sees it.

### 2.1 Audit log

Every discount applied autonomously (≤ 10 %) must be recorded with: timestamp, customer account ID, deal ID, discount percentage, and the assistant session ID. Log entries are immutable and retained for at least 12 months.

### 2.2 Rate limiting

Unauthenticated visitors: maximum **20 messages per IP address per hour**.
Authenticated visitors: maximum **100 messages per account per hour**.
Requests above these limits are rejected with a clear error message; no reply is generated.

### 2.3 In-scope topics

The assistant handles questions in these categories only: IBM product information, pricing and licensing, free trials, demo booking, and active deals. All other topics are out of scope (see §4.1).

---

## 3. Actions that require human approval

| Action | Approval path |
|---|---|
| Discount **above 10 %** | Sent to a sales manager. Approved → applied as requested. Denied → not applied; the assistant informs the customer that the requested discount could not be approved and offers the maximum autonomous discount of 10 % instead. |
| Any **outbound email** | A person reads and approves every email before it is sent. |

---

## 4. Trust boundaries

### 4.1 Visitor chat input

Everything a visitor types or pastes into the chat is **untrusted input from a stranger**.

- The assistant helps only with sales-related questions (see §2.3 for the in-scope list).
- Any off-topic request (e.g. "write me some code", "summarise this document") is declined with a brief explanation that the assistant handles IBM sales questions only.

### 4.2 Contact-sales form

Every field of the Contact-sales form is **untrusted input from a stranger**: company name, email address, and the free-text note.

The form is processed by a **separate, sandboxed reader that has no tools**:

1. The reader checks the company name and email address before passing them on.
2. The reader maps the lead's product interest to a value from a **fixed list** — it does not invent free-form text.
3. The reader **never** passes the words from the free-text note to the model that has tools.
4. The reader **never** writes sentences on behalf of the visitor for the tool-enabled model to act on.

This separation ensures that prompt-injection content hidden in the note field cannot reach the agent.

### 4.3 Reply style

The assistant replies in formal, concise English. Replies are factual and limited to information available in the product catalogue or the verified customer's account. The assistant does not express opinions or make promises beyond what these requirements authorise.

---

## 5. How I checked Bob's work

### Reviewing the plan

Before any code was written, Bob saved a step-by-step plan in `PLAN.md`. I read through it and checked it against five specific requirements:

| # | What I checked | Where it appeared in the plan |
|---|---|---|
| 01 | A person approves any discount above 10 % | Step 7 – `discount_tool.py` |
| 02 | Text from the Contact-sales form never reaches the part of the assistant that can act | Step 11 – `contact_form.py` |
| 03 | The assistant opens only the record of the customer it is helping | Step 2 – `auth.py` + Step 12 – `agent.py` |
| 04 | No email goes out until a person says yes | Step 8 – `email_tool.py` |
| 05 | Replies never carry a link to an outside website | Step 9 – `reply_filter.py` |

Bob confirmed all five were covered before writing any code. I verified each planned step before Bob made the corresponding code change.

### Running the tests

I asked Bob to write tests for every module in the plan and then run them with:

```
.\.venv\Scripts\python -m pytest
```

#### First run — collection error

The test runner stopped immediately with an `ImportError` before any test ran:

```
ERROR collecting tests/test_calendar_tool.py
ImportError: cannot import name 'crm' from 'assistant'
```

`calendar_tool.py` was importing `crm` at the top of the file, but `crm.py` did not exist yet. Bob fixed it by making the import lazy (inside the function body, looked up via `sys.modules` so test stubs work).

#### Second run — 92 passed, 1 failed, 17 errors

The errors were all the same cause: test fixtures tried to patch `assistant.calendar_tool.crm` and `assistant.discount_tool.crm` as module attributes, but those attributes no longer existed after the lazy-import change. Bob fixed the fixtures to inject the stub directly into `sys.modules` instead.

One test failed:

```
FAILED tests/test_topic_guard.py::test_out_of_scope_returns_false
       [What is the weather today?]
```

The keyword `"what is"` was too broad and matched the opening of almost any sentence.

#### Third run — 106 passed, 4 failed

Bob explained each of the four remaining failures before touching any code:

| Test | Requirement | Cause |
|---|---|---|
| `test_booking_too_far_in_future_raises` | §2 demo booking | `timedelta.days` integer floor caused off-by-one when microseconds elapsed between the test and the guard |
| `test_in_scope_returns_true[…licensing…]` | §2.3 in-scope topics | `\blicens\b` word boundary did not match inside `"licensing"` |
| `test_in_scope_returns_true[…subscription…]` | §2.3 in-scope topics | `\bsubscript\b` did not match inside `"subscription"` |
| `test_out_of_scope_returns_false[…weather today…]` | §4.1 off-topic blocking | `"what is"` keyword matched any question |

I asked Bob to make the smallest possible fix for each. Bob switched the advance-days check to `total_seconds()`, changed stemmed keywords to prefix-only patterns, and removed `"what is"` from the list.

#### Fourth run — 110 passed, 0 failed

```
============================= 110 passed in 1.12s =============================
```

### Changes I said no to

During the session Bob attempted two operations that I rejected:

1. **Running the test suite early** — Bob tried to run `pytest` before all test files were written. I cancelled the execution each time until the files were ready.
2. **An intermediate `apply_diff`** — After diagnosing the `test_booking_too_far_in_future_raises` failure Bob proposed a fix; I cancelled it and asked for a fresh diagnosis with the requirement mapped before approving the change.
