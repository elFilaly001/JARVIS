// Right after the database of a site is written: does it hold what the plan asks for? One second, no model.
import { readdirSync, readFileSync } from 'node:fs'

process.env.DATABASE_FILE = ':memory:'
const plan = JSON.parse(readFileSync('plan.json', 'utf8'))
const wrong = []
const { all } = await import('/job/lib/db.ts')
let files = []
try { files = readdirSync('lib/data').filter((f) => f.endsWith('.ts') && !f.endsWith('.test.ts')) } catch {}
for (const file of files) {
  try { await import(`/job/lib/data/${file}`) } catch (error) { wrong.push(`lib/data/${file} can't be loaded: ${String(error.message).slice(0, 300)}`) }
}
const columns = (table) => all(`PRAGMA table_info("${table}")`).map((c) => c.name)
const tables = plan.things.map((t) => t.table)
if (!wrong.length) {
  for (const { table, fields } of plan.things) {
    const has = columns(table)
    if (!has.length) wrong.push(`there is no table "${table}": lib/data/${table}.ts must make it with CREATE TABLE IF NOT EXISTS`)
    else for (const f of fields.filter((f) => !has.includes(f))) wrong.push(`the table "${table}" has no column "${f}", the plan names it`)
  }
  for (const rule of plan.rules.filter((r) => r.once.length)) {
    const unique = all(`PRAGMA index_list("${rule.table}")`).filter((i) => i.unique).map((i) => all(`PRAGMA index_info("${i.name}")`).map((c) => c.name))
    if (!unique.some((u) => u.length === rule.once.length && u.every((c) => rule.once.includes(c)))) wrong.push(`nothing holds the rule "${rule.say}": lib/data/${rule.table}.ts needs CREATE UNIQUE INDEX IF NOT EXISTS ... ON ${rule.table} (${rule.once.join(', ')})`)
  }
  // a list the visitors choose from (bookings.service_id -> services) that starts empty makes a site nobody can use
  const pointed = tables.flatMap(columns).filter((c) => c.endsWith('_id')).map((c) => c.slice(0, -3))
  for (const table of tables) {
    const one = pointed.find((p) => [p, `${p}s`, `${p}es`, p.replace(/y$/, 'ies')].includes(table))
    if (!one || !columns(table).length || all(`SELECT 1 FROM "${table}" LIMIT 1`).length) continue
    if (plan.pages.some((p) => ['admin', 'staff'].includes(p.who) && [p.does, ...(p.wishes ?? [])].join(' ').toLowerCase().includes(one.replaceAll('_', ' ')))) continue // the owner fills it
    wrong.push(`visitors choose from "${table}", but it is empty: in lib/data/${table}.ts, right after its CREATE TABLE, put the first rows in when there are none`)
  }
}
console.log(wrong.join('\n'))
process.exit(wrong.length ? 1 : 0)
