---
name: typescript
description: Rules for strict TypeScript. Read before writing types or repairing errors of the compiler.
---
# TypeScript, strict

Look things up: `docs typescript <words>`, for example `docs typescript narrowing in operator`.

## What matters most
- Read the FIRST error of `tsc --noEmit` first. The others often come from it. Repair the cause, where the wrong type is made, not where it is noticed.
- Never silence it: no `any`, no `as`, no `!`, no `@ts-ignore`. They hide the mistake, and the program still breaks. (`as const` is fine.)
- What comes from outside (`JSON.parse`, a form, a request) is `unknown` until it was checked:
  ```ts
  function isBook(value: unknown): value is Book {
    return typeof value === 'object' && value !== null && 'title' in value && typeof value.title === 'string';
  }
  const data: unknown = JSON.parse(text);
  const books = Array.isArray(data) ? data.filter(isBook) : [];
  ```
- Is a text one of a fixed list? Compare, don't cast the list:
  ```ts
  const KINDS = ['novel', 'comic'] as const;
  type Kind = (typeof KINDS)[number];
  const isKind = (value: unknown): value is Kind => KINDS.some((kind) => kind === value);
  ```
- Something that is one of several kinds gets a field that says which, and the compiler does the rest:
  ```ts
  type Result = { ok: true; book: Book } | { ok: false; error: string };
  if (result.ok) result.book; else result.error;
  ```
  In a `switch` over the kinds, `default: { const never: never = x; return never; }` makes a forgotten kind an error.
- With `noUncheckedIndexedAccess`, `list[0]` and `map[key]` may be missing: look first (`const first = list[0]; if (!first) return ...`), or loop with `for (const x of list)`.
- Functions that are exported have written parameter and result types. Inside, let TypeScript work them out.
- Types are imported with `import type { Book } from './book'`.

## Mistakes made often
- `x || 0` for a number or a text that may be missing: 0 and '' count as missing then. Use `x ?? 0`.
- `Number('')` is 0 and `Number('abc')` is NaN: check with `Number.isFinite`, and the empty text before.
- `filter` before `map` keeps the wide type, unless the function in it is a type check (`value is Book`).
- `catch (error)`: it is `unknown`. `error instanceof Error ? error.message : String(error)`.
