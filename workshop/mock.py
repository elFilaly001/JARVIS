"""Only the front end, with mocked data and no database (user, 29 December: "just the front with mocked data no database").

start/mock lies over the base of a site: rows in the memory of the server instead of SQLite, and accounts that are only pretended.
The files in lib/data stay the one place the pages ask, so a real back end can take over there later.
"""
import os
import re
import shutil

from body.common import read

START = f"{os.path.dirname(os.path.abspath(__file__))}/start/mock"
HOW = """THIS SITE HAS NO DATABASE. It is only a front end with mocked data. Where your skill speaks of lib/db.ts, SQL, CREATE TABLE or an index, this holds instead:
- `lib/mock.ts` is there, fixed. A file lib/data/<table>.ts looks like this (relative and with .ts):
```ts
import { mock } from '../mock.ts'

export type Booking = { id: number; day: string; slot: string; name: string }
const bookings = mock<Booking>('bookings', [{ day: '2030-03-04', slot: '08:00', name: 'Example guest' }], [['day', 'slot']]) // the last part: only once together

export async function listBookings(): Promise<Booking[]> { return bookings.all() }
export async function addBooking(b: Omit<Booking, 'id'>): Promise<boolean> { return bookings.add(b) !== undefined } // undefined: taken
export async function moveBooking(id: number, slot: string): Promise<boolean> { return bookings.change(id, { slot }) }
export async function cancelBooking(id: number): Promise<boolean> { return bookings.remove(id) }
```
- Every function of lib/data is async, as a request to a back end will be. Between looking and saving in one function there is no await: then nobody comes in between.
- The first rows are believable examples, enough that every page has something to show, with days worked out from today.
- Pages and actions only call lib/data, never lib/mock.ts. The accounts are pretended too, with the same functions as always.

"""


def of(folder):
    return os.path.isfile(f"{folder}/lib/mock.ts")


def set_up(folder, login):
    for rel in ("lib/db.ts", "scripts/make-admin.mjs"):
        if os.path.exists(f"{folder}/{rel}"):
            os.remove(f"{folder}/{rel}")
    for name in ("mock.ts", *(["accounts.ts"] if login else [])):
        shutil.copyfile(f"{START}/lib/{name}", f"{folder}/lib/{name}")


def problem(folder, things):
    """Are all rows there, mocked, with every field and something in them? "" when all is well."""
    found = []
    for thing in things:
        rel = f"lib/data/{thing['table']}.ts"
        text = read(f"{folder}/{rel}")
        if not re.search(rf"\bmock<[^(]*>\(\s*['\"]{thing['table']}['\"]", text):
            found.append(f"{rel}: there is no mock<...>('{thing['table']}', [...]) in it")
        elif re.search(rf"\bmock<[^(]*>\(\s*['\"]{thing['table']}['\"]\s*,\s*\[\s*\]", text):
            found.append(f"{rel}: has no first rows, so the pages have nothing to show")
        elif missing := [f for f in thing["fields"] if not re.search(rf"\b{f}\b", text)]:
            found.append(f"{rel}: the field {missing[0]} of plan.json is missing")
    return "\n".join(found[:6])
