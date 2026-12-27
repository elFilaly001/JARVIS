// Makes somebody an admin. You type this yourself, in this folder, after that person has registered on the site:
//   node make-admin.mjs you@example.com
// There is no route that can do it.
import 'dotenv/config';
import pg from 'pg';

const email = (process.argv[2] ?? '').trim().toLowerCase();
if (!email) {
  console.error('Say who: node make-admin.mjs you@example.com');
  process.exit(1);
}

const db = new pg.Client({ connectionString: process.env.DATABASE_URL });
await db.connect();
const { rowCount: found } = await db.query(`UPDATE "User" SET role = 'admin' WHERE email = $1`, [email]);
await db.end();
console.log(found ? `${email} is an admin now.` : `Nobody has registered with ${email} yet. Register on the site first.`);
