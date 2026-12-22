# perf-watch

**Group:** Break & Test · **Commands:** `/perf`, `/mon`

What to collect while load runs: per-endpoint latency and errors, slow and N+1 queries from `pg_stat_statements`, pool saturation, cache, CPU and memory, idempotency and duplicate checks, growth per tenant, and outside-provider calls; written up as `stats.md` for triage-report.

## When to use it

During a load-sim run, a soak, or when latency, N+1 queries or a leak is suspected.

## Example

In Claude Code:

```
/perf watch the database and the API during the next load run
```

In Codex, Antigravity, Grok Build or Muse Code, name it in the message: `@perf watch the database and the API during the next load run`.

The scripts directly (paths shown for a `.claude/skills` install; use `.agents/skills` for the others):

```bash
# at t0, this database's statistics only (no arguments would reset every database on the server)
psql -d scratch -c "SELECT pg_stat_statements_reset(0, (SELECT oid FROM pg_database WHERE datname = current_database()), 0);"
```

The full instructions the agent follows are in [SKILL.md](SKILL.md).
