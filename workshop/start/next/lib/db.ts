// The database: one file, data/app.db, made the first time it is needed. Only code that runs on the server may import this.
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { DatabaseSync, type SQLInputValue } from 'node:sqlite'

const kept = globalThis as unknown as { database?: DatabaseSync }

function open() {
  if (!kept.database) {
    const file = process.env.DATABASE_FILE ?? path.join(process.cwd(), 'data', 'app.db')
    if (file !== ':memory:') mkdirSync(path.dirname(file), { recursive: true })
    kept.database = new DatabaseSync(file, { timeout: 5000 })
    kept.database.exec('PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON')
  }
  return kept.database
}

/** Every row a SELECT finds. Values go in through the ? marks, never into the text. */
export function all<T>(sql: string, ...values: SQLInputValue[]): T[] {
  return open().prepare(sql).all(...values).map((row) => ({ ...row })) as T[]
}

/** The first row a SELECT finds. */
export function get<T>(sql: string, ...values: SQLInputValue[]): T | undefined {
  return all<T>(sql, ...values)[0]
}

/** INSERT, UPDATE, DELETE or CREATE. Gives the id of a new row and how many rows changed. */
export function run(sql: string, ...values: SQLInputValue[]) {
  const { lastInsertRowid, changes } = open().prepare(sql).run(...values)
  return { id: Number(lastInsertRowid), changes: Number(changes) }
}

/** All of it or nothing of it. */
export function together<T>(work: () => T): T {
  open().exec('BEGIN IMMEDIATE')
  try {
    const result = work()
    open().exec('COMMIT')
    return result
  } catch (error) {
    open().exec('ROLLBACK')
    throw error
  }
}

/** True when an INSERT or UPDATE broke a UNIQUE rule: "that is taken already". */
export const isTaken = (error: unknown) => error instanceof Error && /UNIQUE constraint failed/.test(error.message)
