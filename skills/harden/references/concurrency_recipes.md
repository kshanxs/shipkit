# Concurrency recipes

How to make requests race in an API's tests, and how to fix what they find. The examples are
FastAPI with SQLAlchemy and pytest (async); the same shapes work with any stack.

## 1. Make requests really race

A test client that shares one database session between requests makes them take turns: requests
sent together never race. Give each request its own session and connection, committed or rolled
back as production does (a `racing_client` fixture that overrides the session dependency with a
fresh session per request).

Timing alone rarely puts two requests between the same check and write. A gate does: hold each
request after its first read of a table until all `n` have read it.

```python
# tests/racing.py: the gate, built on SQLAlchemy's events
import contextlib
import threading

from sqlalchemy import event


@contextlib.contextmanager
def all_read_before_any_writes(n: int, table: str, engine, timeout: float = 5.0):
    barrier = threading.Barrier(n, timeout=timeout)
    seen: set[int] = set()
    lock = threading.Lock()
    gate = {"held": 0, "broken": False}

    def after(conn, cursor, statement, params, context, executemany):
        if not statement.lstrip().upper().startswith("SELECT") or f" {table}" not in statement:
            return
        with lock:  # only the first n connections wait; a later read must not hang on a spent gate
            if id(conn) in seen or len(seen) >= n:
                return
            seen.add(id(conn))
            gate["held"] = len(seen)
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            gate["broken"] = True

    event.listen(engine.sync_engine, "after_cursor_execute", after)
    try:
        yield gate
    finally:
        event.remove(engine.sync_engine, "after_cursor_execute", after)
```

```python
async def test_five_creates_at_once_make_one_project(racing_client, two_tenants, engine):
    with all_read_before_any_writes(5, "projects", engine) as gate:
        answers = await asyncio.gather(*(
            racing_client.post("/api/v1/projects", headers=two_tenants.headers_a, json={"key": "WEB", "name": "Web"})
            for _ in range(5)))
    assert gate == {"held": 5, "broken": False}  # all five really met at the gate
    assert sorted(a.status_code for a in answers) == [201, 409, 409, 409, 409]
```

- Assert the gate held every request. A gate that never engaged (its table is read in a way the
  hook does not see, or under another name) or timed out leaves only timing, and the test can
  pass or fail by luck. A lock the fix takes *before* the gated read makes the gate time out:
  the first request waits at the gate while the second waits on the lock. Gate on a table the
  route reads before it takes the lock (the parent row, the roll), so both are past that read
  before either checks.
- Count the rows afterwards on a fresh session: status codes alone do not prove nothing extra was
  written.
- The data the requests read must be committed before they start; a fixture that rolls back is
  invisible to other sessions.
- `n` is the number of requests that reach the read; a request refused earlier (403) never does,
  so the gate gives up after its timeout rather than hang. With a sync driver run the requests in
  threads; with an async driver the event hook still runs per connection.

## 2. Show the test can fail

Remove the guard for one run and watch the test fail (patch the unique constraint's effect away,
or drop the lock): all five are created. Without that run, a passing race test may only show that
the requests did not overlap.

## 3. Fix it in the database

In order of preference:

1. **A unique constraint** on what must not repeat (with a migration). Two inserts cannot both
   succeed whatever the timing. Turn the loser's integrity error into a 409 with a clear message.
2. **A row lock** where the decision reads a row and changes it (a balance, a count against a
   limit, a status):

   ```python
   row = await db.scalar(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
   if row.status != "open":
       raise Conflict("This invoice has already been settled")
   row.status = "paid"
   ```

   The lock lasts until the request's transaction ends. Lock rows in one order everywhere, or two
   requests wait on each other.
3. **An idempotency claim** for a client that may resend: insert a row keyed by
   (account, tenant, key) whose unique constraint stops a second run, and keep the answer.

A Python check ("does it exist?") stays useful for the clear message on the common path; it is
never the guard.

**A job that calls an outside provider.** Schedulers resend a slow tick, so overlapping runs are
normal. Look up, send, then insert sends twice, and the loser's unique-key error rolls back its
other work. Claim first and send only if the claim won:

```python
claimed = await db.scalar(
    insert(Delivery).values(dedupe_key=key).on_conflict_do_nothing().returning(Delivery.id)
)
if claimed is not None:
    await provider.send(message)
```

Decide what a crash between claim and send means for the message (retry it, or report it). To
test the race, hold both runs with a barrier **inside the faked provider** and count its calls. A
gate that wraps `AsyncSession.execute` does not see `session.scalar()`, so that check runs unheld
and the test passes falsely.

## 4. Errors halfway

The request's transaction rolls back when it raises. To show a service leaves nothing half-made,
raise partway through (patch a later step) and count rows afterwards on a fresh session.

## 5. Latency in-process

```python
import asyncio, math, statistics, time

async def timed(client, n, at_once, call):
    gate, felt, served = asyncio.Semaphore(at_once), [], []

    async def one():
        due = time.perf_counter()  # before the gate: waiting for a slot is part of the latency
        async with gate:
            start = time.perf_counter()
            answer = await call(client)
            end = time.perf_counter()
        if answer.status_code < 400:  # a fast error must not improve the percentiles
            felt.append((end - due) * 1000)
            served.append((end - start) * 1000)
        return answer.status_code

    codes = await asyncio.gather(*(one() for _ in range(n)))
    p95 = lambda xs: sorted(xs)[max(0, math.ceil(0.95 * len(xs)) - 1)] if xs else None
    return codes, {"felt_p50": statistics.median(felt) if felt else None, "felt_p95": p95(felt), "server_p95": p95(served)}
```

Report the felt p95 against the stated target: the burst's people all clicked at once, and the
last of them waited for a slot. The server p95 says how long one answer took. With fewer than 200
successful answers, say the p95 is from too few to judge.

In-process figures leave out the network and the server's workers; they compare two versions of
the code, they do not measure capacity. For that, run the server and use `adversarial_runner.py`
or load-sim.
