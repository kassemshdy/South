# دليل الجنوب — Agent Guide

This is the source of truth for AI agent instructions on this repo. Editor/tool-specific
files (`CLAUDE.md`, etc.) should import this rather than duplicate it.

## What this is

An Arabic-first business directory for South Lebanon. FastAPI + PostgreSQL backend,
React/Vite frontend, password auth, admin moderation workflow. Deployed to Railway as
two sets of three services — `postgres`/`api`/`web` and their `-develop`
counterparts — under the `southwork` project — see
`docs/RAILWAY.md` for the live topology and `docs/DEPLOYMENT.md` for environments.

`admin_app/` is a Flutter staff app (Android/iOS) on the same admin API: the
review queue, the listings and the ticket board. Its strings are copied from
the web catalogs by `admin_app/tool/sync_strings.py` and never written
separately -- see `admin_app/README.md`.

## Command Execution Guide

### Backend

Commands MUST run inside the virtualenv:

```bash
cd backend
./.venv/bin/pytest tests/ -q -n auto --dist loadfile   # one database per worker
./.venv/bin/ruff check .
./.venv/bin/mypy app scripts
./.venv/bin/alembic upgrade head
```

Postgres must be running locally first (`pg_ctlcluster 16 main start` in this sandbox);
tests run against a real database (`south_test`), not SQLite.

### Frontend

```bash
cd frontend
npm run build
npx tsc -b
CHROMIUM_PATH=/opt/pw-browsers/chromium-1194/chrome-linux/chrome npx playwright test
```

**These suites run in pull-request CI, not in a development session** — see
*Pull Requests / Deploys* below. The commands are here for when someone asks
for a local run or a CI failure cannot be read from its logs.

Playwright needs both the API (`:8000`) and Vite dev server (`:5173`) running, and a
freshly-migrated + seeded database — a leftover business from a previous run can make the
acceptance spec's negative assertions (pending listing must not be searchable) fail on a
name collision. Reset with `dropdb`/`createdb`/`alembic upgrade head`/`scripts.seed --ensure`
if the suite fails on stale state rather than a real regression.

## No Arabic Text in Source Code

**Every user-facing string lives in a locale catalog, never as a literal in code.**

- Backend: `backend/app/locales/{ar,en}.json`, looked up via `app.core.i18n.translate()`
  or the `LazyText`/`LazyJoin` helpers when a translated parameter is embedded in another
  message (needed so the *reader's* locale wins, not the locale active when raised).
- Frontend: `frontend/src/i18n/locales/{ar,en}.json`, looked up via `useT()`/`useI18n()`.
  `TranslationKey = keyof typeof ar` means a wrong or missing key is a compile error.
- Seed/sample content: `backend/scripts/data/*.json`, not inline in `seed_data.py`.
- Test fixtures: `backend/tests/fixtures/arabic_samples.json` + `tests/samples.py::ar()`,
  and `frontend/e2e/fixtures/*.json` — never a hardcoded Arabic literal in a test file.

**User-facing copy is written by the people who own the product, not by the
agent.** Adding a catalog key is a code change; deciding what it *says* to a
visitor is not. The voice of this site belongs to the people whose project it
is, and text that arrives without them having chosen it reads as
nearly-right — which is worse than missing, because nobody notices it needs
fixing.

So when a change needs a new string, **ask for the wording before writing
it**. A placeholder is fine while the code is being built, as long as it is
flagged as one in the same message rather than left to be discovered on the
live site. The same applies to rewriting existing copy: a rename that sweeps
through thirty strings is mechanical and fine, but changing what a sentence
*means* is the product owner's call.

Where wording has already been supplied — in a message, a voice note, a
screenshot — use it verbatim. Tidying somebody's sentence into your own
register is the same mistake in a smaller costume.

**Arabic copy is Modern Standard Arabic (فصحى), not Lebanese colloquial.**
The catalogs are read by people across the region and by search engines, and
mixed registers read as carelessness — one screen addressing someone as
«شو بدّك تعمل؟» beside another saying «نشاطك قيد المراجعة» is two different
voices. Write «ماذا تريد أن تفعل؟». This is a convention no test can catch,
because colloquial Arabic is still Arabic: the no-Arabic-in-source guard
below has nothing to say about register, so it is on the author and the
reviewer. Markers to watch for: مش، هون، هلق، بعدين، فيك، بدّك، شو، هيك،
عم + verb، يلّا، and the ب- present tense (بتعمل، بيصير).
**One deliberate exception:** the WhatsApp message staff send to approved
shops with no products (`adminShops.noProductsWhatsapp`) is Lebanese, in
the owners' own words (6 Nov 2026): it is a person-to-person chat, not site
copy. Leave it as they wrote it.

`backend/tests/test_i18n.py` scans `backend/app`, `backend/scripts`, `backend/tests` and
`frontend/src`/`frontend/e2e` for Arabic codepoints outside the catalogs and fixture files
and fails the build if it finds one. That test is the actual guard — treat any Arabic
literal outside `locales/`, `scripts/data/`, or a fixture file as a bug, not a style nit.

## Agent Configuration

Everything an agent needs to work here is version-controlled, so it is
reviewed like code and improves when someone fixes it rather than living in
one person's head.

| Path | What it is |
|---|---|
| `AGENTS.md` (this file) | The source of truth. `CLAUDE.md` imports it; editor-specific files should too, never duplicate it. |
| `REVIEW.md` | What a review looks for, in tiers. The blocking tier is the Security Musts below, each with the test that pins it. |
| `.claude/skills/verify-gate/` | The fast pre-push checks, the full gate for when it is asked for, and the traps that have actually cost time here. |
| `.claude/skills/steward/` | How to drive a PR on this repo: branch base, the five CI jobs, red checks, review comments. |
| `.claude/skills/ship-release/` | Promoting `develop-claude` to `master-claude`, with the pre-flight that establishes no data is lost. |
| `.claude/skills/triage-loop/` | One pass of the ticket board: pick a ticket, fix it, open a PR, record it. What the scheduled routine runs. |
| `.claude/commands/verify.md` | Slash command; it invokes the skill rather than restating it, so there is one copy to keep correct. |
| `.claude/settings.json` | Pre-approved tools. Read-only commands and MCP reads are allowed; anything that writes still prompts. |
| `docs/MCP.md` | The agent-facing MCP server: read the whole directory, write only to the ticket board. |
| `docs/STATE_MACHINES.md` | Every status column as a state machine: the audit, the decisions, the open issues, and the prompt to re-run it. Read before adding or changing a status. |

**When a mistake repeats, fix the artifact rather than the instance.** A skill
or a line in this file is worth more than a correction in one conversation,
which is gone next session. Three of the traps in `verify-gate` are there
because an agent hit them in this repo, not because they were predicted.

### The scheduled triage routine

A Routine runs `triage-loop` on a schedule: one ticket per pass, a pull
request, and a comment on the ticket saying what happened. It reads the
board through the claude.ai **South connector** (the deployed `mcp`
service); a pass run by hand can use the local server instead, with
`SOUTH_API_URL`, `SOUTH_AGENT_EMAIL` and `SOUTH_AGENT_PASSWORD` set. It
**stops and says so when neither answers** rather than finding something
else to do — an unconfigured pass that improvises is
how invented work becomes a pull request.

A ticket filed by staff is built rather than skipped for want of detail
(the owners' decision, 3 Nov 2026): the routine takes the most reasonable
reading, lists its assumptions on the ticket and the pull request, flags
any wording it had to write as a placeholder, and lets the develop site and
the approval step correct it. Tickets from anyone else are still skipped
with a question when they need a product decision.

It runs every three hours (the owners' decision, 31 Oct 2026). A fix whose
CI is green is merged into `develop-claude` and checked on the develop site;
the ticket gets a comment with the pull request and the develop link and
moves to `NEEDS_APPROVAL`, which posts it to the Telegram chat with a mention
of the owner (`TELEGRAM_MENTION`) and an «اعتمِد» button to the ticket
(to the owner's private chat instead when `TELEGRAM_OWNER_CHAT_ID` is set,
the owners' request of 2 Nov 2026). A
person approving it there moves it to `APPROVED`; the next pass releases
approved tickets -- only when every commit waiting on develop belongs to one
-- checks the live site and moves them to `DONE`.

It does not have to wait for the schedule. Moving a ticket to `TODO` or
`APPROVED` calls the routine's API trigger (`app/services/triage_trigger.py`,
the owners' request of 1 Nov 2026), so a run starts within a minute. The
call carries only the ticket's id and column -- never ticket text -- runs on
the owners' Claude subscription rather than an API key, is skipped within
five minutes of the last one, and does nothing without both
`CLAUDE_TRIAGE_FIRE_URL` and `CLAUDE_TRIAGE_TOKEN` on the API. The schedule
stays as the fallback for anything skipped.

Three things it is not allowed to do, and none of them are oversights:
approve or suspend a listing (the MCP server has no such tool), approve its
own fix, or release anything a person has not moved to `APPROVED`.

The agent signs in as the existing administrator account, so the board cannot
tell the routine's tickets and comments apart from that person's own. That is
a legibility cost rather than a security one, and a second admin row fixes it
whenever it starts to matter — nothing in the design assumes one.

### Patterns borrowed from elsewhere

The skills here follow the open Agent Skills format and take their structure
from [getsentry/skills](https://github.com/getsentry/skills), which is worth
reading before writing a new one. Borrowed deliberately:

- **`SKILL.md` is a router, not an encyclopedia.** Checklists, tables and
  commands in the skill; deep knowledge in `references/`, and every reference
  named with an explicit "open when ..." reason so it is fetched on purpose
  rather than by default.
- **A `SPEC.md` next to each skill states its maintenance contract** — what
  the skill must stay in step with, and what would make it wrong. These files
  describe commands and CI jobs, so they go stale silently; the contract says
  where to look.
- **A description written for routing**, dense with the words someone would
  actually use, because it is the only thing read when deciding whether the
  skill applies.
- **An explicit stopping condition on any loop.** `steward` takes its
  state-to-action table and its two-attempts-then-ask rule from that repo's
  `iterate-pr`.

Not adopted: its Django access and performance review skills, which do not
apply — this backend is FastAPI and SQLAlchemy, so a Django-shaped review
would mislead rather than help.

## How Somebody Gets Onto This Site

There is **no self-service sign-up**, and no way in but a password. What
there is, end to end:

```
public form (+ Turnstile)  →  User(OWNER, password_hash NULL, identity set,
                                    ID scan attached)
                              + Business/TalentProfile(PENDING_REVIEW)
administrator audits it    →  approve / reject, in the queue that already existed
"issue credentials"        →  password generated, shown ONCE, wa.me link opens
                              WhatsApp Web with the message written
owner signs in (phone+pw)  →  dashboard (no forced change)
```

Five things about it are load-bearing rather than incidental:

- **An application is stored as the listing itself**, pending review — not as a
  separate "application" table. The moderation queue, the serializers and the
  admin screens then work unchanged and approval has nothing to migrate. What
  makes that safe is the account having no password: the row exists, but nobody
  can act as its owner until a person has looked at it.
- **Both registration routes answer the same sentence whatever happened**,
  including for a phone number that already has an account — which is neither
  refused nor acted on. Answering differently would turn the form into a way to
  ask which numbers are registered, and attaching the listing to the existing
  account would let a stranger put a listing in someone else's dashboard.
  `tests/test_registration.py` pins both. The application is not thrown away,
  though: it is kept in `discarded_applications`, without its ID scan, where
  only an administrator can read it (`/admin/applications`), so a real owner
  applying twice is not silently lost — `tests/test_discarded_applications.py`.
  A reviewer who has made sure it is the account holder's own (typically a
  shop after a services profile) can **add it to that account**, pending
  review, with the account's identity left as it was (the owners' decision,
  28 Oct 2026): a person decides, so the form itself still attaches nothing.
- **An issued password is returned exactly once** by
  `POST /api/admin/users/{id}/credentials`, stored only as a hash, and relayed
  by the administrator from their own WhatsApp. This application never sends
  it anywhere. Issuing a second one replaces the first and signs out any
  session opened with it. The issuing administrator's **browser** keeps it in
  local storage beside the account's `token_version` and shows it only while
  `GET .../credentials` reports that version unchanged (the owners' request,
  27 Oct 2026); the server still never holds the plaintext, and another
  browser never sees it.
  The WhatsApp message it travels in is the owners' to word (with a channel
  or group link if they like) at `/admin/site-settings`: only the template is
  stored, under an admin-only route because a group link may be private, and
  it is filled with the password in the issuing browser (28 Oct 2026).
- **An issued password is the owner's to keep** (the owners' decision,
  replacing a forced change on first sign-in). The WhatsApp message it
  arrived in is their record of it; a lost one is replaced by issuing another.
  The accepted cost: the password stays readable in that chat for as long as
  the chat exists. An owner can still replace it from their account page,
  which bumps `token_version` so whoever else read that chat is signed out.
  `must_change_password` is no longer set, but `get_current_user` still shuts
  every owner route with a 403 for an account that carries it, so turning the
  forced change back on is one line in `AuthService.issue_password`.
- **The applicant's identity is collected on the public form**, and written
  onto the `users` row rather than the listing. The reviewer is deciding
  whether this is a real person from the South, so asking afterwards would put
  the decision before the evidence. Everything in the Security Musts about
  identity applies unchanged: no public schema carries any of it, and the
  reviewer reads it through `OwnerIdentityOut` on the payload they are already
  looking at.
- **The ID scan arrives with the application**, which is why the two register
  routes take multipart rather than JSON. That is not an anonymous upload
  endpoint: the file is accepted only as part of an application that
  succeeds, behind the same captcha and the same rate limits, refused before
  anything is created if it is too large or is not a document, and written
  against the account that application creates in that application's
  transaction. A number that already has an account never gets its document
  stored, not even with the set-aside application — otherwise guessing a
  number would be a way to put a file on somebody else's account. `VerificationDocumentService.validate`
  exists to make the "refused before anything is created" half possible, and
  `tests/test_registration.py` pins every clause of this paragraph.
  **A business application also carries the shop's logo, and must** (the
  owners' decision, 30 Oct 2026): a shop cannot be approved without one, so
  it is asked for up front rather than added by the reviewer. The same rules
  hold -- accepted only with an application that succeeds, refused before
  anything is created when missing or not an image (`ImageService.validate`),
  never stored for a number that already has an account.

**Staff have roles, and one table decides what each may do.** Every
`ADMIN` account carries a `StaffRole` -- manager, reviewer, support, content
editor or viewer (the owners' decision, 26 Oct 2026). `require_admin` looks
each admin route up in `app/core/permissions.py` by method and path: every
role reads, documents/export/staff reads are restricted, and every write
must be listed in `WRITES` or it is the manager's alone.
`tests/test_permissions.py` fails when an admin write has no explicit entry,
so a new admin route is a decision rather than an accident. Staff are
invited by a manager at `/admin/staff` with a password shown once and sent
on WhatsApp, like an owner's; a manager cannot change their own account,
and the last active manager cannot be demoted or disabled. The frontend
mirrors the table in `features/admin/staffAccess.ts` only to hide what a
role cannot use -- the API is the guard.

**A reviewer may look at an owner's account; a manager may also edit it,
but never take it over.** `POST /api/admin/users/{id}/view-as` (manager and
reviewer only, never an administrator's account) issues a 30-minute session
that is the owner's own, carrying the administrator's id and token version.
`_enforce_view_only` in `app/core/dependencies.py` runs before any route:
it ends the session when either side's sessions are revoked, refuses every
write from a reviewer's (the owners' decision, 29 Oct 2026), and lets a
manager's write through (the owners' decision, 30 Oct 2026) -- except the
routes in `OWNER_ONLY_WRITES`, the owner's password and the account's
deletion, which would take the account from its owner. Each allowed write
is logged with both ids, the method and the path, and the Telegram archive
records it as the administrator's (so it is not posted as the owner's
own). The frontend keeps the session in the tab's session storage, apart
from the administrator's own, and its banner says which mode it is in.
`tests/test_view_as.py` pins it; a write that gets through a reviewer's
session, or reaches `OWNER_ONLY_WRITES` from a manager's, is a bug in the
guard, not a missing check in the route.

**Sign-in is one form for everybody.** `POST /api/auth/login` takes an
`identifier` — a phone number for an owner, an email address for an
administrator — and a password, and the account's role decides what the token
opens. `POST /api/auth/admin/login` still exists, deliberately unlinked, as
the way back in when the main form is broken; an administrator locked out of a
deployment has nobody to ask.

**OTP sign-in was removed, not disabled.** No SMS or WhatsApp gateway was ever
obtainable, so the only provider that ever ran was the development one, which
issues a fixed code — mounted on a deployment, that is a way in for anyone who
knows a phone number, not a login. The account is still keyed by phone number,
so a gateway arriving later is a **second door onto the same account**, not a
migration; it would be new code rather than a flag, which is the right price
for something that hands out sessions.

## Security Musts

- **Never commit secrets.** `SECRET_KEY`, `ADMIN_PASSWORD` and the admin bootstrap
  password are Railway environment variables, never literals in code, docs, or commit
  messages. `SEED_OWNER_PASSWORD` is the one deliberate exception and is therefore not
  a secret: it is the demo accounts' password, it is in `.env.example`, and
  `Settings.enforce_production_safety` refuses to boot production with it set.
  `ADMIN_PASSWORD` has **no default** anywhere: the repository is public, so a
  default admin password in it is anybody's. A deployed process refuses to start
  without one, or with `PUBLISHED_ADMIN_PASSWORDS` (the default it once shipped,
  still readable in history), and the e2e specs read theirs from
  `E2E_ADMIN_PASSWORD`, which CI generates per run.
- **Scope every business query to its owner.** Dashboard/owner endpoints (`/api/my/*`)
  must filter by the authenticated user's id — never trust a business id alone from the
  request. See `app/repositories/business.py` for the existing scoping pattern before
  adding a new owner-facing endpoint.
- **Public endpoints only ever return `APPROVED` businesses.** A pending/rejected/
  suspended listing must be invisible to an unauthenticated request, both via search and
  via its direct `/business/{slug}` URL — the acceptance test asserts this explicitly.
- **An account holder's identity is stored on `users`, and no public schema carries it.**
  Legal name, birth year, gender, marital status, place of civil registration and place
  of residence describe the person, not a listing — one account holds one copy, shared by
  its talent profile and every business it owns, set through `PATCH /api/me`. Publishing
  any of them means adding the field to a public `*Out` class, which is the only thing
  standing between those columns and the open internet: read it back through
  `OwnerIdentityOut` on a review payload instead. `tests/test_identity.py` pins that
  boundary, so treat a failure there as a disclosure bug rather than a stale assertion.
  **One exception, by the holder's own choice:** a displaced owner may tick
  "show visitors that I am displaced" on their account page
  (`users.show_displacement`, off by default, the owners' decision of 29 Oct
  2026), and only then is `pre_displacement_place` published, as
  `displaced_from` on their listings, through `User.published_displacement`.
  The directory filter uses the same condition, so it never finds someone the
  badge would not show — `tests/test_displacement.py`.
- **The view counter stores nothing about a visitor.** `listing_view_daily`
  holds a listing id, a UTC date and an integer — no address, cookie, session
  id, user agent or fingerprint. That is what made per-listing analytics
  acceptable here at all, so it is pinned by
  `tests/test_views.py::test_the_counter_table_stores_nothing_about_a_visitor`,
  which asserts the exact column set. A visitor-identifying column is a
  design change to argue for, not a convenience to add while debugging. The
  consequence is a labelling rule with teeth: without a per-visitor
  identifier the number is a count of **views**, never of visitors or
  people, and every string that renders it must say so.
- **Private uploads never reach the `/media` mount.** Local storage keeps ID
  scans, CVs, a business's official papers and ticket attachments on the same
  disk as the photographs, and `/media` serves that disk to anyone. The mount
  refuses every folder in `PRIVATE_MEDIA_FOLDERS` (`app/main.py`), built from
  each private service's `STORAGE_FOLDERS`; a new service that stores
  something private must export its folder there, or the file is public to
  anyone who learns its name. `tests/test_media.py` pins it.
- **A public route reads the caller through `Viewer`, never `OptionalUser`.**
  `OptionalUser` returns None only for a request with no token and raises 401
  for a bad one, and the frontend attaches whatever token is in local storage
  to every request — so an expired session would 401 the public listing pages.
  `Viewer` degrades to anonymous. See `app/core/dependencies.py`.
- Production refuses to boot with a weak `SECRET_KEY` or with `SEED_OWNER_PASSWORD`
  set — see `Settings.enforce_production_safety()` in `app/core/config.py`. Don't
  weaken this to make a deploy easier; fix the underlying config instead.
- **Nothing an owner authenticates with may reach Sentry.** Both SDKs run with PII
  collection off, and `app/core/observability.py` additionally drops the query string
  and request body and recursively redacts credential-shaped keys. A business's
  *published* phone number is public and deliberately survives — `tests/
  test_observability.py` pins that distinction, so widen `SENSITIVE_KEYS` rather than
  loosening the scrub.
- **A visitor's position is used for one request and kept nowhere.** The
  directories' nearest-first order sends `lat`/`lng` rounded to about a
  kilometre, from session storage, never in the page URL; the browser is
  asked only when someone chooses «الأقرب إليّ». Query strings are dropped
  from uvicorn's access line (`DropQueryString` in `app/core/logging.py`)
  so neither a position nor a search term reaches the deployment logs —
  `tests/test_map_pin.py` pins it.
- **Everything users save is copied to a Telegram chat, ID scans included.**
  The owners' decision (24 Oct 2026), made knowing the cost:
  `app/services/telegram_archive.py` posts each commit in which a
  non-administrator creates something -- applications, orders, products,
  listings, reviews; edits and deletions are not posted -- as labelled
  Arabic lines from the backend catalog (`telegram.*`): what was added, who
  saved it, their phone, the shop with its category and town, the few
  fields that say what it is (a product's title and price, an order's
  items, a review's rating and text), the shop's Instagram/Facebook pages
  and a link to the admin screen that reviews it, with the shop's logo as
  the photo (the owners' choices, 26-27 Oct 2026; identity fields are never
  sent as text) -- and, only with
  `TELEGRAM_SEND_FILES` on (off by default; the owners started with text
  alone), every stored file attached. `scripts/telegram_backfill.py` sends
  the history, one business at a time, while `TELEGRAM_BACKFILL` is set
  (`1`, a slug or `all`), recording each as a `tgb:` row in `site_settings`
  so nothing goes twice. Copies live on Telegram's servers and every group member's
  device, and **account deletion does not reach them**; who is in the group is
  the access control. Inert without both `TELEGRAM_BOT_TOKEN` and
  `TELEGRAM_CHAT_ID`. Password hashes and session counters are never sent
  (`SKIPPED_COLUMNS`), and httpx is held at WARNING because a bot API URL
  carries the token -- `tests/test_telegram_archive.py` pins both. A new
  table users write to belongs in `ARCHIVED_TABLES`. Every 3 hours the live
  API also sends the **whole database as a plain `.sql` file** to the same
  chat (the owners' decision, 28 Oct 2026; every 3 hours rather than every
  hour since 31 Oct; `app/services/telegram_db_backup.py`):
  the `users` rows are written by the app's own `COPY` with `password_hash`
  emptied and `token_version` reset, so the file restores a whole site
  without anyone's password -- `tests/test_telegram_db_backup.py` pins it.
  Only the `.sql` file goes: the CSV album added on 9 Nov was removed at
  the owners' request on 10 Nov 2026.
  A new column that signs someone in belongs in `REDACTED_USER_COLUMNS`.
- **No Shopify or Cloudflare credential lives in this application.** They
  are the Shopify Connector's, encrypted there. Janoubona's own secrets for
  it, `CONNECTOR_API_KEY` and `CONNECTOR_WEBHOOK_SECRET`, are Railway
  variables; production refuses a connector URL without both, or one that
  is not https. A partner API key is shown once and stored as its SHA-256
  only. Deleting a listing or an account tells the connector after the
  commit (`forget_stores`), which revokes the store's token and removes its
  DNS record. `tests/test_shopify.py` pins the signature check.
- **Deleting an account deletes its files too.** `AccountDeletionService`
  removes the rows in one transaction and then every file they pointed at,
  private documents included; a new upload type that belongs to an account
  must be added to `_files_of`, or it outlives the person who asked for it
  to be gone. Administrators cannot delete themselves this way.

## Error Tracking

Two Sentry projects under the `dotcom-yj` org, owned by the `south` team:
`south-api` (backend) and `south-web` (frontend). Each is wired by a DSN set per
service in Railway — `SENTRY_DSN` on `api`/`api-develop`, `VITE_SENTRY_DSN` on
`web`/`web-develop` — and both SDKs are inert without one, so local tracebacks
never leave the machine and the test suite never touches the network.
`SENTRY_RELEASE` is set to `${{RAILWAY_GIT_COMMIT_SHA}}` so an error points at the
deploy that introduced it.

## Agent-Facing MCP Server

`mcp-server/` exposes the directory over MCP: **read all of it, write only to
the support ticket board.** Full detail in `docs/MCP.md`; the parts that
constrain how you work on it:

- It is an **HTTP client of the API**, holds no database connection, and
  imports nothing from `backend/app`. Writes therefore land on a service, which
  calls a repository — there is no second path into the database, and no
  database credential to leak. Keep it that way: a direct session here would
  bypass every rule the service layer enforces.
- It has **its own virtualenv**, because `mcp` requires `pydantic>=2.12` and
  the backend pins `pydantic==2.10.4`. Never install `mcp` into
  `backend/.venv`.
- **Owner identity is redacted in `south_mcp/redaction.py`** before any tool
  returns. `AdminBusinessOut`/`AdminTalentOut` carry `owner_identity` and the
  owner's personal phone for a human reviewer; an agent never needs them, and
  ticket text is written by other people. Widen `REDACTED_KEYS` rather than
  loosening the strip — `mcp-server/tests/test_redaction.py` is the guard,
  the counterpart to `backend/tests/test_identity.py`.
- **Ticket screenshots and PDFs are readable** through `get_ticket_attachment`
  (UUID ids only, images and PDFs only); identity papers, CVs and business
  documents are not.
- **No tool moderates a listing or reads a personal document.** Approving,
  rejecting, suspending and the verification/CV downloads are deliberately
  absent, and a test asserts no tool name matches them.
- `update_ticket` is **one** tool that routes `status` to `/move` and
  everything else to the edit route, because the edit route silently ignores a
  status and answers 200.

## Third-Party Commerce (Shopify, Yalla Pay, AdsTalk)

**Janoubona is the door, not the shop** (the investor's model, 30 Oct 2026).
Each shop sells through its **own** Shopify store; payment and delivery
happen there (Yalla Pay is a Shopify app), and this codebase holds no payment
code. **An administrator connects a shop's store on its behalf** at
`/admin/shopify` (the owners' decision, 4 Nov 2026): owners never see Shopify
in their dashboard, and there is no owner route for it. Every staff role
reads the page; connecting, resending, subdomains and disconnecting are the
manager's. A connected shop's buy buttons are public at once.
Full detail in `docs/COMMERCE.md`; the partners' reference is
`docs/PARTNER_API.md`. What constrains how you work on it:

- **The Shopify side is a separate service**, the shared **Shopify
  Connector** (its own repository, `kassemshdy/shopify-connector`): one
  Shopify app serving several websites. It holds the app's credentials,
  every store's token and the Cloudflare zone. Janoubona holds none of
  them -- only `CONNECTOR_URL`, its API key and the webhook secret -- and
  must stay that way: a Shopify or Cloudflare call from this repository is
  a design change, not a shortcut.
- **One direction for now: Janoubona -> connector -> Shopify.** A product
  change on a connected shop is queued in `integration_outbox` by a session
  hook (`app/services/outbox.py`) in the same flush, and sent to the
  connector by a worker in the API's lifespan
  (`app/services/connector.py`). Do not call the connector from a route for
  a product: a rolled-back edit must send nothing, and a crash after commit
  must lose nothing.
- **What visitors see comes from the connector's webhooks**, mirrored in
  `store_links` / `item_links`, and is believed only with its signature
  (`X-Connector-Signature`, at most 5 minutes old). Buy links are public
  only while the mirror says the store is connected
  (`app/services/storefront.py`).
- **Prices are never converted** (the connector refuses a currency the
  store does not sell in, and reports why).
- **The partner feed publishes nothing a visitor cannot read**: approved
  listings, available products, built from the public serializers.
  `tests/test_partner_api.py` is its `test_identity.py`.

## Optional Integrations Are Inert Without Their Variable

Every third-party integration follows the Sentry pattern above: a `VITE_`-prefixed
variable set per service in Railway, and **nothing at all when it is unset** — no
script tag, no network request, no half-configured UI. Local development and the
test suite therefore never phone home, and never pollute anyone's numbers with a
developer's own clicks.

**A `VITE_` variable is a build argument, not a runtime one.** Vite inlines
`import.meta.env.VITE_*` when the bundle is compiled, so setting it as a Railway
*service* variable does nothing on its own — `npm run build` never sees it, the
value comes out undefined, and the feature looks simply "not configured" with
nothing in the logs to say otherwise. Every such variable must therefore be
declared as an `ARG`+`ENV` pair in **`backend/Dockerfile`**, whose Node stage
builds the bundle the API actually serves (`frontend/Caddyfile` proxies
`/assets/*` to the API rather than serving the web image's own copy), and kept in
step in `frontend/Dockerfile`. Adding a new `VITE_` variable means editing both
Dockerfiles, not just the Railway dashboard.

| Variable | Effect when unset |
|---|---|
| `VITE_SENTRY_DSN` | The frontend SDK does not initialise. |
| `VITE_GA_MEASUREMENT_ID` | No analytics script is injected and no page view is sent (`src/services/analytics.ts`). |
| `VITE_SOCIAL_INSTAGRAM` / `_FACEBOOK` / `_TIKTOK` | Only a fallback now: Facebook and Instagram are set by an administrator at `/admin/site-settings` (with the site's phone, WhatsApp and email), and that value wins. A link with no URL from either source is not rendered; with no contact detail or account at all, the «اتصل بنا» nav item, footer block and `/contact` page all disappear. The social icons are in the footer and on `/contact` only, never the header, at the owners' request (`src/components/layout/SocialLinks.tsx`, `useSiteSettings`). |
| `VITE_TURNSTILE_SITE_KEY` | No captcha widget on the public registration forms, and no token is sent (`src/components/ui/Turnstile.tsx`). The backend follows the same rule from its side: with `TURNSTILE_SECRET_KEY` unset it verifies nothing, so the two halves are never half-configured. |
| `VITE_CLARITY_PROJECT_ID` | No Clarity tag is injected and no session is recorded (`src/services/clarity.ts`). Gated harder than the rest — see below. |
| `VITE_SUPPORT_WHATSAPP` | The assisted-listing offer — "contact us and we will list it for you" — is not rendered anywhere (`src/features/onboarding/AssistedListing.tsx`). A number with no digits in it counts as unset, because the guard is `whatsappHref` itself. |

Analytics additionally **drops the query string (from `page_location` too)
and skips `/dashboard`**: `?q=…` carries whatever someone typed into search,
which can be a person's or a shop's name. Widen those exclusions rather than
narrowing them. **`/admin` is measured as staff activity** (the owners'
decision, 29 Oct 2026): ids in its paths become `:id`, its pages send no title,
a link there reports where it goes but never its text, and a button's label is
dropped when it looks like a phone number or an email. A signed-in account is
sent only as GA's User-ID (the opaque account id) with `user_type` and
`staff_role` -- never a name, phone or email, which Google's terms forbid
anyway. Staff are `user_type` admin, so visitor reports filter them out.

**Clarity is not a page counter and is not gated like one.** It records the
session and replays the page, so the same exclusions applied per page view
would be worth nothing: a recording cannot be un-started, and once the tag is
on the page it captures the rest of the session, SPA navigations included. The
screens behind a sign-in are not pages of a catalogue — the account page holds
the identity fields named in the Security Musts, the moderation queue holds
them for every owner plus documents and CVs, and the credentials panel puts an
issued password on screen in plaintext. A replay of any of those is a
disclosure.

So the decision is made **before the script loads**, which is the only moment
it can be made, and `initClarity()` refuses on either of two conditions: a
session token exists in local storage, or the current path is already private.
Signing in is a full navigation to `/dashboard`, so an owner or administrator
is never recorded at all. The deliberate consequence is that Clarity here
measures **anonymous visitors on the public directory** and says nothing about
how owners use their dashboard. Do not add a way to start it later from a
route change — that is the gate.

Masking is a setting in the Clarity dashboard rather than a tag parameter, so
the project is set to **Strict**. The gates should mean no recording ever
contains a private screen; strict masking is what makes that survive a
mistake, including on the one screen a signed-out visitor types into — the
public application form, where they enter the phone number that becomes their
login.

## Maps and Stars

- **Maps are OpenStreetMap through Leaflet** — free, no key, no account,
  which is what the owners chose over Google's paid maps. Leaflet is its own
  chunk, fetched only by pages that draw a map (`features/map/MapView.tsx`),
  and the listing pages link to Google Maps for directions, which is free.
  Every seller must pin themselves (the town is enough): the pin is part of
  readiness and of both public applications.
- **An administrator's approval alone publishes a testimonial**, on a
  business or a service profile; the listing's owner reads what is
  published and neither approves nor hides (the owners' decision, round 3).
  **Stars count every published rating and nothing else**, so the average
  is the average of what the page shows and a visitor can check it.

## Deploy Gotchas (learned the hard way)

- **Anything that writes to `/app/var/media` must run in the container that actually has
  the volume mounted.** Railway's `preDeployCommand` runs in a separate, volume-less
  container — seeding images there silently discards them. Migrations and seeding both
  run from the API image's own start command (`backend/Dockerfile` →
  `docker-entrypoint.sh`) for this reason.
- **Never drop a table that has data** (the owners' rule, 4 Nov 2026). A
  migration removes a table or column only through
  `drop_table_if_empty` / `drop_column_if_empty` in
  `app/database/migration_safety.py`, which look first and refuse when a row
  or a value would be lost; the migration then fails in its transaction and
  the deploy stops with the reason. A direct `op.drop_table`,
  `op.drop_column` or raw `DROP` in any `upgrade()` fails
  `tests/test_migration_safety.py`; its three `HISTORIC` revisions predate
  the rule and are not a precedent. A new migration's `downgrade()` drops
  nothing either: undoing it is a new migration through the same helpers.
- **Only a site's own releases migrate its database.** A second deployment
  pointed at the same database (a staging copy on real data) sets
  `SKIP_MIGRATIONS=1`, which `docker-entrypoint.sh` honours by not running
  alembic. On 3 Nov 2026 a Shopify staging service without it ran its
  branch's migrations on new.janoubona.net's database; the revision it left
  there was one master did not have, and every deploy of that site failed
  with `Can't locate revision` until it was put back.
  `tests/test_entrypoint.py` pins the switch.
- **No apostrophe anywhere inside the `gosu appuser sh -c '...'` block of
  `docker-entrypoint.sh`, comments included.** It closes the quote: the rest
  of the script is dropped, the shell exits 0, uvicorn never starts and the
  deploy fails its healthcheck with nothing in the log. Two releases failed
  this way on 29 Oct 2026 («The owners' full list»).
  `tests/test_entrypoint.py` runs the real file with stubbed commands.
- **A Railway volume is mounted with root ownership regardless of the image's `USER`.**
  The API container starts as root, `chown`s the mounted volume, then drops to `appuser`
  via `gosu` before running anything — see `backend/docker-entrypoint.sh`.
- **`seed_businesses` self-heals missing image bytes**, not just missing rows: it checks
  `storage.exists()` per image, not just whether the `Business` row exists, and
  regenerates anything missing. This matters because a business row can survive a bad
  deploy while its files don't.
- **The production database was lost once, on 2026-10-04,** because the old
  `postgres` service was a plain container with no disk and was redeployed. It
  is now Railway's own **`Postgres`** service on a persistent disk. Never
  redeploy, delete or reconfigure it without a fresh backup and the owner's
  explicit go-ahead.
- **The database is copied into the bucket at every API boot (before
  migrations) and once a day**, under the private `backups/db/` folder
  (`app/services/db_backup.py`, `scripts/backup_db.py`); `/media` refuses the
  folder. An API that starts against an empty database while uploads exist
  raises a fatal Sentry error instead of starting quietly — treat it as an
  emergency and follow `docs/RESTORE.md`.
- **Everything in the bucket is also copied to an Amazon S3 bucket**
  (the owners' decision, 6 Nov 2026; `app/services/media_replica.py`):
  uploads, private documents and the database backups, at boot and every
  `REPLICA_INTERVAL_HOURS`, inert without `REPLICA_S3_BUCKET`. It only
  adds -- nothing in the replica is replaced or deleted, so it keeps
  backups the site has pruned; their lifetime there is the AWS bucket's
  lifecycle rule. That bucket holds ID scans and full database dumps, so
  it must have "Block all public access" on, and its key must be one that
  can only list, read and write that bucket.
- **And to a Google Drive folder** (the owners' decision, 13 Nov 2026;
  `app/services/drive_replica.py`): the same files, private documents and
  database dumps included, by the same only-adds rule
  (`media_replica.replicate`), keeping the bucket's folder layout, at boot
  and every `GDRIVE_INTERVAL_HOURS` (6). It signs in one of two ways: a
  service account (`GDRIVE_FOLDER_ID` + `GDRIVE_SERVICE_ACCOUNT_JSON`, raw
  or base64, Railway variables only), or -- the owners' choice -- a manager
  pressing «Connect Google Drive» at `/admin/site-settings`
  (`app/services/gdrive_oauth.py`; needs `GDRIVE_OAUTH_CLIENT_ID` and
  `GDRIVE_OAUTH_CLIENT_SECRET`). That asks Google for `drive.file` only (the
  folder it creates and nothing else), binds the round trip to the manager
  with a signed 10-minute `state`, and stores the refresh token in
  `site_settings` **encrypted** with a key derived from `SECRET_KEY`,
  because that table travels to Telegram and into every backup --
  `tests/test_gdrive_connect.py` pins all three. The owners can browse
  it with a Google login, which is the point and the risk: whoever the
  folder is shared with reads every ID scan, so it is never shared by link,
  and account deletion does not reach it.
- **The same Google connection makes online sessions** (the owners'
  request, 21 Dec 2026; `app/services/google_sessions.py`). It also asks for
  `calendar.app.created`, so it reaches only the "Janoubona sessions"
  calendar it creates; an older Drive-only connection reads as "connect
  again". An activity with «create in Google» ticked gets, on save, a copy of
  the feedback-form template (made once from the owners' questions, then
  edited by staff in Google Forms) and an event with a Meet link; both links
  go only to people who sign up (`ActivityRegistrationResult`), and a sign-up
  that gives an email is added as a guest so Google sends the invitation. A
  Google failure never stops the save: it shows as `google_sync_error`.
- **Uploads can live in a private bucket instead of the volume.** With
  `STORAGE_BACKEND=s3` and no `S3_PUBLIC_BASE_URL`, files go to the bucket but
  are still served at `/media/<key>` by the API (`_mount_bucket_media`), so the
  URLs in the database never change and `PRIVATE_MEDIA_FOLDERS` is refused
  exactly as on disk — `tests/test_media_bucket.py` pins both. Never set
  `S3_PUBLIC_BASE_URL` on a bucket holding private folders: it would make every
  ID scan and CV reachable by name. `scripts/copy_media_to_bucket.py` runs at
  boot and copies whatever is on the volume that the bucket lacks, so the move
  is: attach the bucket and set the variables with the volume still mounted,
  confirm the files serve, and only then detach the volume. A service with a
  volume cannot run two instances, so every deploy of `api` has a minute or two
  of 502s until it is gone.
## Testing Conventions

- Backend tests run against a real Postgres (`tests/conftest.py`), truncating tables
  between tests rather than mocking the database.
- New Arabic-language assertions or fixtures go through `tests/samples.py::ar(key)` and
  `tests/fixtures/arabic_samples.json` — never a literal string in the test file.
- The Playwright acceptance spec (`frontend/e2e/acceptance.spec.ts`) reads its expected UI
  text from the same catalog the app renders from (`ar.json`) and its test data from the
  same seed files the app is loaded with, so it can't silently drift from what's actually
  shipped.

## Pull Requests / Deploys

- **The test suites run in pull-request CI, not in the development session.** A full
  local gate cost six to eight minutes of backend pytest and another eight of Playwright
  before every push, and CI runs the same thing on every PR anyway (issue #121). Before
  pushing, run only the fast static checks: `ruff check .` and `mypy app scripts` in
  `backend/`, `npx tsc -b` in `frontend/`, and `pytest tests/test_i18n.py` for the
  no-Arabic guard, which takes seconds and is the check most often tripped by a comment.
  Run the full suites locally only when asked, or when a CI failure cannot be diagnosed
  from its log.
- **CI is five jobs, and nothing merges until all five are green:** Backend (pytest,
  ruff, mypy), Frontend (tsc, build), MCP server, Admin app (Flutter analyze, test),
  and E2E (Playwright). A red job is
  diagnosed from its log; the E2E job uploads screenshots, traces and both server logs
  as the run's `e2e-results` artifact on failure. Say which check failed and why before
  pushing a fix, and never merge a red PR to save a cycle.
- `master-claude` auto-deploys the live services (`api`, `web`, on the `Postgres`
  database). `develop-claude` deploys the develop preview (`api-develop`, demo
  data, its own database and bucket; `docs/RAILWAY.md`): it is where pull
  requests are merged after CI, and a release is a pull request from it into
  `master-claude`. Treat `master-claude` as
  production: verify locally first, and check Railway deploy status/logs after
  pushing rather than assuming success.
