---
name: stack-backend
description: "Conventions and test workflow for a backend API, single-user, multi-user or multi-tenant: module layout, tenant isolation when the project is multi-tenant (404 for another tenant's record, 403 for another tenant's header), access checks when it is not, the request's transaction, races held by constraints or locks, permissions and their data migrations, reviewed migrations, caching, time zones, linting, and running the tests with uv (Python) or the Node equivalents. Use when adding or changing a router, service, model, schema, migration, permission, cache, job or test in the API; and when the user says 'backend', 'API', 'endpoint', 'migration', 'test backend', 'run tests' or 'test <module>'."
---

# Backend API

The rules a backend API keeps, whatever the framework. The examples are FastAPI with
SQLAlchemy and Pydantic run through **uv**; [references/node.md](references/node.md) maps each rule
to Node (Express, Fastify or NestJS with Prisma or Drizzle). The project's own README and code
win over this file: when they disagree, follow the code and say so.

Find the API first: the `[stack]` table of `shipkit.toml` may name it (`api_dir = "apps/api"`);
otherwise look for `pyproject.toml` with fastapi, django or flask, or `package.json` with express,
fastify or @nestjs.

The project profile (`python3 $SK/switchboard/scripts/project.py show`, where `$SK` is the skills
folder this skill is installed in) says which sections apply: a section marked **[multi-tenant]**
applies only when `tenancy = "multi-tenant"`; **[self-hosted]** only for a server people run
themselves. With one user per install, scope by the authenticated user (or by nothing, when the
app has one user) and keep the access rules in "Access without tenants".

## Module layout

Each feature is one package (`app/<module>/` or `src/modules/<module>/`):

| File | Holds |
|------|-------|
| `router.py` | Thin handlers: auth, permission checks, 404s. No queries |
| `service.py` | Queries and business rules; takes the session and ids, never the request |
| `schemas.py` | Request and response models (Pydantic v2, or zod in Node) |
| `models.py` | ORM models |

Register a new router in one place (`main.py`) under `/api/v1/<module>`. Shared pieces live
together: the request context (the tenant, when there are tenants), permissions, rate limiting, the cache helpers, the session
dependency.

## Tenant isolation (non-negotiable) **[multi-tenant]**

Every tenant-scoped endpoint takes a verified tenant context. It reads the tenant header (for
example `X-Workspace-ID`), checks the caller holds an active role there, and loads their
permissions once.

```python
@router.post("/", response_model=schemas.ProjectOut, status_code=201)
async def create_project(data: schemas.ProjectIn, user: CurrentUser, db: DbSession, ctx: TenantContext):
    ctx.require("projects.create")
    return await service.create_project(db, workspace_id=ctx.workspace_id, owner_id=user.id, data=data)
```

- Authorize with `ctx.require(...)`, never with a role the client sends.
- Filter every query by the tenant id from the context, never from the body or query string.
- A record of another tenant, named by its id, answers **404** (as an id that does not exist), so
  tenants cannot probe each other's ids. Another tenant's header answers **403**. A missing
  permission, or a record outside the caller's scope inside their tenant, answers **403**.
- Platform operators (your own staff) get read-only access through an audited support path, never
  a silent bypass.

## Access without tenants

When the project is not multi-tenant:

- One dependency checks the caller (the password, token, API key or session) on every route that
  reads or changes data; health and the sign-in page are the only exceptions, and a test lists them.
- With several users, a record of another user answers **404**, as for tenants above.
- **[self-hosted]** Every state-changing route refuses a foreign or missing `Origin` (or checks a
  CSRF token); the `Host` header is checked against an allow-list (DNS rebinding); the server binds
  where the docs say; secrets and tokens are stored `0600` and never logged.
- When any rule decides access over the request path (with or without tenants), read the path from
  the server's routing scope in one function (never from a URL rebuilt from headers, enforced by a
  test or lint rule), and in a pattern that forbids, write an id as "anything but a slash" — or
  attach the rule to the matched route's name or template. Check proxies and gateways too: two
  layers that parse the path differently create the same gap.

## The request's transaction

One request, one transaction: commit when the handler returns, roll back when it raises. In
FastAPI make sure the commit happens **before** the answer is sent (recent versions take
`Depends(get_db, scope="function")`; check yours), or a failed commit is already answered 2xx.
Hold every route to it with a test.

A check in Python ("does it already exist?") is not a guard when two requests arrive together. A
unique constraint or a row lock (`SELECT ... FOR UPDATE`) is. See the harden skill for how to make
two requests really race in a test.

Work queued to run after the commit (publish an event, invalidate a cache) is dropped when the
request's transaction rolls back, but not when only a savepoint inside it does. In SQLAlchemy,
`after_rollback` can fire for a savepoint's rollback too; clear such a buffer in
`after_soft_rollback` only when the rolled-back transaction is the outer one
(`not previous_transaction.nested`), and test a handler that catches an error inside
`begin_nested()` and then commits.

A savepoint only catches a conflict raised inside it. SQLAlchemy's `begin_nested()` first flushes
every pending change, so a unique conflict on a row changed before the block is raised outside
the savepoint and aborts the outer transaction (Postgres then refuses every further statement),
and the handler can no longer load the winning row to answer 409. Enter the savepoint before you
change the row, flush inside it, and catch `IntegrityError` around the block:

```python
try:
    with session.begin_nested():
        item.slug = new_slug
        session.flush()
except IntegrityError:
    winner = session.scalar(select(Item).where(Item.slug == new_slug))  # still works
    raise Conflict(winner.id)
```

Test it with two separate sessions taking the same unique value: the loser gets the conflict
answer and can still query the winner's row in its outer transaction.

## Calling outside services

Applies to any call to a service the database does not control: push, SMS, email, payments,
another team's API.

- **Never hold a database connection or transaction across the call.** A slow provider then holds
  pool connections and row locks for seconds, and the pool runs dry under load. Claim the work and
  commit (a row moved to `sending`), make the call with no transaction open, then record the
  outcome in a second short transaction. A job recovers rows left in the claimed state past a
  timeout, since the process can die between the two.
- **Sort failures by whether the provider may already have acted** before adding retries. A
  refused connection or a 4xx before the request was read is safe to retry; a read timeout, a
  dropped connection after sending, or an "accepted, then failed" answer may have sent the message
  or taken the money. Retry those only with the provider's idempotency key, or mark them for a
  person or a status check, never automatically.
- Tests: a stub provider that sleeps shows whether a connection is held during the call (check the
  pool's checked-out count from inside the stub); a stub that times out after accepting shows no
  second send.

## Permissions

Keep one catalogue of permissions and which roles hold them. A database that already exists does
not pick up a catalogue edit: a new or newly granted permission also needs a data migration that
inserts it idempotently (`INSERT ... ON CONFLICT DO NOTHING`).

## Migrations

- Every model change has a migration. Check the head first (`uv run alembic heads`); autogenerate
  is a draft (`uv run alembic revision --autogenerate -m "..."`), review it.
- Make upgrades safe on a database that may be partly migrated, and make every new migration go
  down and up again cleanly.
- Tests that build tables with `create_all` hide a missing migration: keep one test that runs the
  real chain and compares the result with the models (columns, checks, `ondelete`).
- SQLAlchemy stores Python `None` in a `JSON` or `JSONB` column as JSON `null` by default, and
  `IS NOT NULL` lets that row through. Declare nullable columns with `JSONB(none_as_null=True)`.
  For existing data, filter with `jsonb_typeof(col) <> 'null'` or guard in Python. Test a row cleared
  by assigning `None`, not only one that never had a value.
- Renaming a stored value that an HMAC, seal or signature covers (a type or status string inside
  the signed identity) makes every record issued before the rename fail verification: codes
  already printed or sent stop verifying. Do not re-seal in the migration, since the migration job
  often runs without the signing key. Rename the value in the migration (rows kept, a downgrade
  that renames it back), and in the sealing function map the new name to the one records were
  sealed under (`SEALED_AS = {"new_type": "old_type"}`), so old and new records seal and verify
  alike. Test it: seal a record under the old value, rename it as the migration does, and assert it
  still verifies; the test must fail without the alias.
- Alembic's default `alembic_version.version_num` is `varchar(32)`. A longer, descriptive revision id
  fails `alembic upgrade` with `value too long for type character varying(32)` on the version
  update, after the migration's own work: an index built with `CREATE INDEX CONCURRENTLY` inside
  `autocommit_block()` is already committed, so the index exists and the version did not move.
  Schemas built from the models never run that update, so only the real chain shows it. Keep
  revision ids at 32 characters or fewer, with a test that loads every file in the versions folder
  and asserts `len(revision) <= 32` (skip it if the project widened the column), and write
  `CONCURRENTLY` steps with `IF [NOT] EXISTS` so a re-run recovers.
- When several processes may run migrations at start-up and take an advisory lock to go one at a
  time, do not wait in `pg_advisory_lock`: the waiting session's snapshot is one that
  `CREATE INDEX CONCURRENTLY` in the lock holder must wait out, so the two wait on each other.
  Poll `pg_try_advisory_lock` with a short sleep, outside any transaction.
- An embedded database (SQLite in a file the app owns) gets a copy before a migration that touches
  data: `VACUUM INTO` a backup, then migrate. See `references/node.md` for the Node details,
  including why a synchronous subprocess or file read must never run on a request path.

## Query plans (Postgres)

- A driver with a statement cache gets a generic plan from the sixth run of a statement on a
  connection (perf-watch has how to see it). For a statement measured to suffer from it (a
  tenant-wide aggregate, a value-dependent date window), plan it for its values with
  `SET LOCAL plan_cache_mode = force_custom_plan` at the start of that work: it is scoped to the
  transaction, so it works behind a transaction pooler, and costs about a millisecond of planning
  per statement. Hold it with a test that checks the setting is sent before the first such query.
  It is not a blanket fix: apply it, or a rewrite such as a `MATERIALIZED` CTE, only where a
  measurement on the target host shows the win in both plan modes.
- A plan test on a test database that inserts rows in an uncommitted fixture transaction runs
  against a table with no statistics, so indexes led by the same column tie and the planner's
  choice flips between runs. Give the query a property only the intended index provides (an
  `ORDER BY` matching its key) rather than loosening the assertion.

## Cache

The database is the source of truth. Two kinds of helper: ones that raise on a cache error (for
one-time codes and anything that must fail visibly) and safe ones that never raise and back off
(for read caches). Delete by pattern with `SCAN`, never `KEYS`. Version cache keys
(`proj:v1:*`) and put the tenant (or user, when there are several) in every key; invalidate on writes.

- Redis pub/sub ignores the database number: a client on DB 3 hears what a client on DB 5
  publishes. Put the environment, and the DB number when tests share a server, in channel names.
- A stream (server-sent events, a WebSocket) that a browser opens without its token often comes
  through a short-lived ticket. Rate-limit and authorize the ticket's issue, make each ticket
  single-use and short-lived, and do not rate-limit the stream request by address, where many
  people behind one network share a budget.

## Time

"Today" comes from one function that knows the right time zone (the tenant's, the user's, or the
install's: `tenant_today()`, `local_today()`),
never `date.today()` or `datetime.now()`: servers run on UTC, and a day boundary is a bug factory.
Test it.

## Moving a route to another service

Applies when routes move one at a time from an old service to a new one behind a gateway that
answers the moved routes and proxies the rest (the strangler pattern), or when a service is split.
Skip it for a single service.

- **The old framework's middleware is part of the route's contract.** List what it added to every
  answer and did on every request: rate-limit headers (`X-RateLimit-Limit`, `-Remaining`), CORS
  headers (`Access-Control-*`, `Vary: Origin`), and the shared rate-limit budget each request
  spends. Contract tests assert those headers on a 200, a 401 and a 403, the 429's body and
  headers, and that two paths served by different services spend one budget. Check `HEAD` and
  `OPTIONS` too: some frameworks (axum) answer `HEAD` for a `GET` route where the old one answered
  405.
- **Decide whether to hand a request back to the old service before counting it**, so a request
  proxied there is not rate-limited twice.
- **Before porting a write, list its side effects, and stop if one cannot be matched**: rows,
  ledger and audit entries, cache keys or generations bumped, notifications, and everything run
  after the answer (background tasks, push, jobs). Work the old service did in-process after the
  response has no queue the new one can use; porting without it drops it silently. Route those
  requests back to the old service (decided before the rate limit), or add an explicit hand-off
  endpoint, rather than inventing a mechanism mid-port.
- **A setting that changes behaviour reaches both services, and a missing one fails at start.**
  The old service may read it from its own `.env` while the new one reads only its environment;
  the new one then treats the feature as off and carries on without error. Document the setting
  for both, and refuse to start when a feature is on without the secret it needs.
- **Service-to-service calls are counted by the public rate limit.** A hand-off call from the new
  service hits the old one's anonymous per-address limit and gets 429 under load. Exempt a call
  only when it carries an internal token, compared in constant time
  (`hmac.compare_digest`); a wrong or missing token is still counted.
- **Contract-test teardown compares every table's row count before and after**, not only the
  tables a test meant to write; a hand-kept purge list misses the ledger or idempotency table a new
  write test adds.
- Behaviour that looks bound to a browser session can often be reached over HTTP: a test sign-in
  that returns a refresh token, exchanged once, gives a session-bound token. Mind the refresh
  endpoint's own rate limit, and the per-address limit on unauthenticated requests when the suite
  runs often.
- A replay of live traffic against a shared database connects read-only at the session level
  (`default_transaction_read_only=on` in the connection options), so anything the app tries at
  start-up, such as `CREATE INDEX`, is refused instead of run.

## Running and testing (uv)

```bash
uv sync                                   # the environment, from uv.lock
uv run pytest -q                          # the suite
uv run pytest -n auto                     # in parallel with pytest-xdist: give each worker its own database
uv run pytest -k <module> -v              # focused
uv run ruff check --fix && uv run ruff format
uv run alembic upgrade head
```

- Tests use the real database and cache when the code does (start them with Docker Compose), with
  one test database per xdist worker, and per git worktree when agents run in parallel (put the
  worktree's folder name in the database name).
- Build **every** database name a test creates, scratch and migration-check databases included,
  with one function. Postgres silently truncates names to 63 bytes, which can drop the worker
  suffix and make workers share a database. Keep the worker at the end and test that names for a
  long worktree and several workers are unique and at most 63 bytes:

  ```python
  def db_name(label: str, worktree: str, worker: str) -> str:
      name = f"{label}_{worktree}_{worker}"
      if len(name.encode()) <= 63:
          return name
      digest = hashlib.sha256(name.encode()).hexdigest()[:10]
      room = 63 - len(digest) - len(worker.encode()) - 2
      return f"{label[:room]}_{digest}_{worker}"
  ```

  The symptom: `pg_database_datname_index` duplicates or `database ... does not exist`, in
  migration tests, only under `-n`.
- Isolate the cache the same way: lease each test process its own Redis DB number (or key prefix),
  per worker and per worktree. Suites sharing one DB flush each other's keys, and the failures look
  like unrelated flakes that cluster when several suites run at once.
- A Postgres container keeps Docker's 64 MB `/dev/shm` unless the compose file sets `shm_size`;
  several suites in parallel can crash it into recovery. `docker compose restart` does not apply a
  compose change; `docker compose up -d` recreates the container with it.
- A run that crosses midnight (in UTC or in the time zone "today" uses) can fail many
  date-dependent tests at once. Before blaming the change, re-run only the failing files, and the
  same tests on a clean checkout of the base branch; failures that also happen there, or vanish on
  the re-run, are not the change's.
- Write test output files (PDFs, screenshots) to a gitignored folder.
- Lint and format must pass before a change is done; a deliberate exception gets
  `# noqa: <code> - <reason>` on its line.
- Local sign-in shortcuts for tests (test tokens, magic links) are refused in production by a
  check that has its own test.

After a model, router or permission change, always run the access tests and the migration-chain
test: **[multi-tenant]** another tenant's id, another tenant's header and each role; otherwise each
route without credentials and, with several users, another user's id. Add them for every new
endpoint.

## Finishing a change

1. Run the focused tests; report failures with their output.
2. Add a changelog line for every change, a bug fix included (docsync skill: `changelog.py add`).
3. Follow docsync for the rest: the feature's spec, its tracker row, `check_docs.py --changed`.
4. A new or changed entity: seedbed skill (the seed, the data map). A screen to wire: wire-api.
