// Makes somebody the owner of the site, or one who works there. Only you run this, no page can make an owner:
//   node scripts/make-admin.mjs you@example.com
//   node scripts/make-admin.mjs her@example.com staff
import path from 'node:path'
import { DatabaseSync } from 'node:sqlite'

const email = (process.argv[2] ?? '').trim().toLowerCase()
if (!email) {
  console.error('Say who: node scripts/make-admin.mjs you@example.com')
  process.exit(1)
}
const db = new DatabaseSync(process.env.DATABASE_FILE ?? path.join(process.cwd(), 'data', 'app.db'))
const role = process.argv[3] === 'staff' ? 'staff' : 'admin'
const { changes } = db.prepare('UPDATE accounts SET role = ? WHERE email = ?').run(role, email)
console.log(changes ? `${email} is ${role === 'staff' ? 'staff' : 'an admin'} now.` : `Nobody has registered with ${email} yet.`)
