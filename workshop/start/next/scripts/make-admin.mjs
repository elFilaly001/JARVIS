// Makes somebody the owner of the site. Only you run this, no page can do it:
//   node scripts/make-admin.mjs you@example.com
import path from 'node:path'
import { DatabaseSync } from 'node:sqlite'

const email = (process.argv[2] ?? '').trim().toLowerCase()
if (!email) {
  console.error('Say who: node scripts/make-admin.mjs you@example.com')
  process.exit(1)
}
const db = new DatabaseSync(process.env.DATABASE_FILE ?? path.join(process.cwd(), 'data', 'app.db'))
const { changes } = db.prepare("UPDATE accounts SET role = 'admin' WHERE email = ?").run(email)
console.log(changes ? `${email} is an admin now.` : `Nobody has registered with ${email} yet.`)
