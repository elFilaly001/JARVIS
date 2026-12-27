---
name: nextjs
description: Rules for Next.js 16 with the app folder. Read before writing pages, forms, server actions or data loading.
---
# Next.js 16 (app folder)

Look things up instead of guessing: `docs nextjs <words>`, for example `docs nextjs revalidate after a server action`.

## What matters most
- Files in `app/` are server components. They can be async and read data themselves. No `useEffect` and no own API route to load data for a page.
- `'use client'` goes on the first line of a file only when it uses state, events or browser things. Keep such files small. They never import the database or `node:` modules.
- The address `/books` is the file `app/books/page.tsx`, `/books/[id]` is `app/books/[id]/page.tsx`. `app/page.tsx` is the first page `/`: leave it, unless it is meant.
- `params` and `searchParams` are Promises:
  ```tsx
  export default async function Page({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ q?: string }> }) {
    const { id } = await params;
  ```
  `cookies()` and `headers()` need `await` too.
- A page without any of these is made ONCE, at build time, also when it reads a file or a database. When its data can change: `await connection()` (from `next/server`) at its top.
- Changing data: a server action in a file `actions.ts` with `'use server'` on its first line. Such a file exports only async functions.
  ```ts
  'use server';
  export async function addBook(before: State, form: FormData): Promise<State> {
    const title = String(form.get('title') ?? '').trim();
    if (!title) return { error: 'The title is missing' };
    save(title);
    revalidatePath('/books');   // from next/cache: every page that shows this data
    return { error: '' };
  }
  ```
  Everybody on the internet can call an action: check every value and the login inside it.
- `redirect()` works by throwing: never inside `try`.
- Something that isn't there: `notFound()` from `next/navigation`.
- Links: `<Link href>` from `next/link`. A change of address in the browser: `useRouter` from `next/navigation`.

## Commands
- Check types: `tsc --noEmit`. Check everything: `next build`. There is no `next lint` any more.
- Packages can't be installed here. Use what is in `package.json`.

## Mistakes made often
- `params.id` without `await`; `useRouter` from `next/router`; `getServerSideProps` (that is the old `pages/` folder).
- `middleware.ts`: it is called `proxy.ts` now, with a function `proxy`.
- `useSearchParams` without a `<Suspense>` around the component: the build fails.
- An action that saves but does not call `revalidatePath`: the list stays old.
