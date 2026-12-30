// Mocked data: rows in the memory of the server, no database. After a restart the first rows are back.
// Fixed: call it from lib/data, don't change it. When a real back end is there, only the files in lib/data are written anew.
import { writeFileSync } from 'node:fs'

type Row = { id: number }
type Kept = { rows: Row[]; next: number; once: string[][] }
const kept = globalThis as unknown as { mocked?: Map<string, Kept> }
const tables = (kept.mocked ??= new Map())

/** Only for the trial, which looks at the rows from outside. */
function show() {
  if (process.env.MOCK_FILE) writeFileSync(process.env.MOCK_FILE, JSON.stringify(Object.fromEntries(tables)))
}

/** One kind of row. `first` = the rows that are there from the beginning. `once` = the fields that may be there only once TOGETHER, like [['day', 'slot']]. */
export function mock<T extends Row>(name: string, first: Omit<T, 'id'>[], once: (keyof T & string)[][] = []) {
  if (!tables.has(name)) tables.set(name, { rows: first.map((row, at) => ({ ...row, id: at + 1 })), next: first.length + 1, once })
  show()
  const table = () => tables.get(name) as { rows: T[]; next: number }
  const taken = (row: T) => once.some((fields) => table().rows.some((r) => r.id !== row.id && fields.every((f) => r[f] === row[f])))
  return {
    /** Every row, as copies: changing one of them changes nothing here. */
    all: (): T[] => table().rows.map((row) => ({ ...row })),
    /** The new row, or undefined when it would break `once`. */
    add(values: Omit<T, 'id'>): T | undefined {
      const row = { ...values, id: table().next } as T
      if (taken(row)) return undefined
      table().next++
      table().rows.push(row)
      show()
      return { ...row }
    },
    /** False when there is no such row, or when the change would break `once`. */
    change(id: number, values: Partial<Omit<T, 'id'>>): boolean {
      const at = table().rows.findIndex((r) => r.id === id)
      const row = { ...table().rows[at], ...values, id } as T
      if (at < 0 || taken(row)) return false
      table().rows[at] = row
      show()
      return true
    },
    remove(id: number): boolean {
      const before = table().rows.length
      table().rows = table().rows.filter((r) => r.id !== id)
      show()
      return table().rows.length < before
    },
  }
}
