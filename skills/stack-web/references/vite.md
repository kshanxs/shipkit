# Plain Vite

A Vite app runs its tools through `package.json` scripts. Use the package manager its lock file
names.

```bash
pnpm install --frozen-lockfile     # or: npm ci, bun install --frozen-lockfile, yarn install --frozen-lockfile
pnpm run typecheck                 # tsc -b or tsc --noEmit (or vue-tsc, svelte-check); see below
pnpm run test                      # usually: vitest run
pnpm run lint                      # eslint . or oxlint
pnpm run build                     # vite build (tsc -b && vite build in the React template)
pnpm run dev -- --port 5173        # vite; pass a free port when several worktrees run at once
```

If a script is missing, add it rather than typing the tool by hand in CI. Typical `package.json`:

```json
{
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "typecheck": "tsc -b",
    "test": "vitest run",
    "lint": "eslint ."
  }
}
```

**A typecheck that checks nothing.** When the root `tsconfig.json` holds only `"files": []` and
`references` (the React template), `tsc --noEmit`, with or without `-p .`, checks no file and exits
0. Use `tsc -b` there (the referenced configs set `noEmit`); `tsc --noEmit` is right only for a
config that includes files itself. `python3 $SK/stack-web/scripts/check_typecheck.py <app folder>`
(`$SK` is the skills folder) finds such a script in `package.json`; CI steps that call `tsc`
directly are yours to read. Before trusting any check's pass, make it fail once: add `const n:
number = "x"` to a source file, run the command, and remove the line.

Vitest config lives in `vite.config.ts` under `test` (`environment: 'happy-dom'`), or in
`vitest.config.ts`. Environment variables the browser may read start with `VITE_` and are public:
never a secret.
