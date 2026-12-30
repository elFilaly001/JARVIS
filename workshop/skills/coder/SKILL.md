---
name: coder
description: The coder of a site made by Jarvis. How such a project is built, which parts are there already, and how it is checked. Read before writing any file.
---
# The coder

One part at a time. Before you write, read `brief.md`, `design.md` and the files your part touches. The texts are in `messages/en.json`, the colours in `app/globals.css`.

## What is there already. Call it, never change it
- `lib/db.ts`: `all<T>(sql, ...values)`, `get<T>(...)`, `run(...)` → `{ id, changes }`, `together(() => ...)`, `isTaken(error)`. SQLite, synchronous.
- `lib/accounts.ts`: `requireAccount()`, `requireStaff()`, `requireAdmin()`, `currentAccount()` → `{ id, email, name, role }` (role: 'user', 'staff' or 'admin'), `setStaff(email, works)` for the owner's page about who works there. `lib/account-actions.ts`: `login`, `register`, `logout` for forms. `lib/account-state.ts`: `noErrors`.
- `components/site/`: `<Menu>` (links of the header; floats on a phone), `<Languages>`, `<Choice name label options={[{ value, label }]} defaultValue error />` (a list to choose from), `<Photo name="..." label={t('...')} focus="object-center" first className="absolute inset-0" />` (`first` for the one of the hero), `<Icon name="..." className="size-6" />`; the names that are there stand at the end of `design.md`, `<Reveal>` (comes in when scrolled to).
- The READY PARTS of your order (forms, windows, lists, tabs, menus, messages) are built on Base UI (`@base-ui/react`). What none of them does you may build with Base UI yourself, in the colours of the theme; never write the keyboard and focus of a menu or a window by hand.
- `i18n/navigation.ts`: `Link`, `redirect({ href, locale })`, `usePathname`, `useRouter`. ALWAYS these, never those of `next/link` and `next/navigation` (`notFound` is from `next/navigation`).
- `app/[locale]/layout.tsx` draws `Header` and `Footer` of `components/site/header.tsx` and `footer.tsx`: those two are yours.

## Texts
- No text in the code, not even one word or an aria-label. Server: `const t = await getTranslations('book')`. Client: `useTranslations('book')`. `t('booked', { day, time })`.
- A text that is missing: add it to `messages/en.json`, in the group of its page. Never touch `fr.json` and `ar.json`, they are made from it.
- An action returns the NAME of a text (`error: 'taken'`), the page translates it. Dates and money: `useFormatter()` / `getFormatter()` of next-intl, never put together by hand.

## Pages
- Every page: `export default async function Page({ params }: { params: Promise<{ locale: string }> })`, first line `setRequestLocale((await params).locale as Locale)`.
- A page that shows data that changes: `await connection()` from `next/server`.
- For who is logged in: the first line is `const account = await requireAccount()`, in the page AND in every action it uses. The same with `requireStaff()` for who works there and `requireAdmin()` for the owner: they see everybody's rows. On a visitor's own page every SELECT, UPDATE and DELETE asks for `account_id = ?` with `account.id`.
- Exactly one `<h1>`.

## Data: `lib/data/<thing>.ts`
```ts
import { all, isTaken, run } from '../db.ts'   // relative and with .ts, so that the tests can run it

run(`CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, slot TEXT NOT NULL, name TEXT NOT NULL)`)
run('CREATE UNIQUE INDEX IF NOT EXISTS one_booking_a_slot ON bookings (day, slot)')   // the rule is held by the DATABASE

export type Booking = { id: number; day: string; slot: string; name: string }

/** False when somebody was faster. */
export function addBooking(b: Omit<Booking, 'id'>): boolean {
  try {
    run('INSERT INTO bookings (day, slot, name) VALUES (?, ?, ?)', b.day, b.slot, b.name)
    return true
  } catch (error) {
    if (isTaken(error)) return false
    throw error
  }
}
```
- Looking first and then saving is NOT enough for "only once": two people can look at the same moment. A UNIQUE index is.
- Table and column names exactly as in `plan.json`. Money in whole cents. Days `YYYY-MM-DD`, times `HH:MM`.

## Forms
- `actions.ts` beside the page, `'use server'` on top, exports only async functions. The type and the first value of the state stand in `state.ts` beside it, never in `actions.ts`: Next.js breaks on it, and the compiler doesn't see it. Check EVERY value there: length, format, that a choice is one that is offered, that a day is not in the past. Then `revalidatePath('/', 'layout')`.
- `useActionState`, an error text at each field, every typed value comes back as `defaultValue`, the button switched off only while it is sending. A choice comes back as `defaultChecked`. After success the visitor reads what happened, with the real values in it, in an element with `role="status"` right ABOVE THE BUTTON: that is where he looks.
- Real fields with a `name` and a `<label htmlFor>`: a choice of times is a group of radio inputs, a day `<input type="date" min>`. A round button that is hidden (`sr-only`) needs a label that shows the choice: `has-checked:border-accent has-checked:bg-accent has-checked:text-on-accent`. A list of more than six is `<Choice>`, never a `<select>`: the browser's own list takes no design. Never a `<div onClick>`. A choice that decides what comes next (the day) is a `<form method="get">`, read from `searchParams`.
- A button in a list ("Cancel") is a small form of its own with a hidden `id`.

## Looks: Tailwind classes in the component, nothing else
- Only the colours of the theme: `bg-paper bg-surface bg-accent bg-dark`, `text-ink text-quiet text-on-accent text-on-dark text-bad text-good`, `border-line`. `font-title` with `font-heading` (the weight), `rounded-box`, `rounded-button`. No hex values, no `gray-500`.
- `start`/`end`, `ms-`/`me-`, `ps-`/`pe-`: Arabic runs from right to left. Never `left`, `ml-`, `text-left`.
- Phone first, then `md:` and `lg:`. Nothing wider than the screen; long words break. Everything that can be clicked is at least 44 px high and shows its focus.
- The hero: `relative isolate`, the `<Photo>` at `absolute inset-0 -z-10`, over it `bg-linear-to-r from-paper via-paper/85 to-transparent rtl:bg-linear-to-l`, the words at the start.
- Same buttons and fields everywhere: put them once in `components/ui.tsx` and use them.

## Before you say you are done
Run `tsc --noEmit`, and `node --test lib/data/*.test.ts` when there are tests. Repair the cause, never with `any`, `!` or `@ts-ignore`.
