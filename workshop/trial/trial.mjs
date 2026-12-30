// Tries a finished site the way people use it, inside the cage and with a throwaway database. Writes what it found to .trial/found.json.
//   node /opt/trial/trial.mjs        reads .trial/plan.json: { login, pages: [{ path, who }], rules: [{ say, table, fields }], languages }
// 1 it is built and starts   2 every page and link opens   3 every form is sent and the data is really there
// 4 what may exist once is asked for six times at the same moment   5 strangers and other people see and change nothing   6 pictures of every page
import { spawn, spawnSync } from 'node:child_process'
import { createHash, randomBytes } from 'node:crypto'
import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import http from 'node:http'
import { DatabaseSync } from 'node:sqlite'

const PORT = 3100
const HOME = `http://localhost:${PORT}`
const DB = '/tmp/trial.db'
const plan = JSON.parse(readFileSync('.trial/plan.json', 'utf8'))
const first = plan.languages[0]
const found = { problems: [], tested: [], untested: [], pictures: [] }
const seen = new Set()
const problem = (where, what) => {
  const text = `${where}: ${what}`
  if (!seen.has(text) && found.problems.length < 40) found.problems.push(text)
  seen.add(text)
}
const end = () => {
  writeFileSync('.trial/found.json', JSON.stringify(found, null, 1))
  process.exit(0)
}
// Without a database (plan.mock) the site shows its rows in a file: { table: { rows, once } }
const MOCK = '/tmp/trial-mock.json'
const mocked = () => { try { return JSON.parse(readFileSync(MOCK, 'utf8')) } catch { return {} } }
const people = { everyone: '', account: '', other: '', staff: '', admin: '' }
const RANK = ['everyone', 'account', 'staff', 'admin'] // who may do more
if (plan.mock && plan.login) for (const who of ['account', 'other', 'staff', 'admin']) people[who] = randomBytes(32).toString('hex')
const { everyone, ...inside } = people
const env = { ...process.env, DATABASE_FILE: DB, TRIAL: '1', ...(plan.mock ? { MOCK_FILE: MOCK, ...(plan.login ? { MOCK_PEOPLE: JSON.stringify(inside) } : {}) } : {}) }

// ---- 1 built and started ----
rmSync(DB, { force: true })
rmSync(MOCK, { force: true })
const built = spawnSync('next', ['build'], { env: { ...env, DATABASE_FILE: '/tmp/build.db', MOCK_FILE: '' }, encoding: 'utf8' })
if (built.status !== 0) {
  problem('next build', (built.stdout + built.stderr).replace(/^.*(?:Creating an optimized|Next\.js \d).*$/gm, '').trim().slice(-2500))
  end()
}
let log = ''
const server = spawn('next', ['start', '-p', String(PORT)], { env })
for (const out of [server.stdout, server.stderr]) out.on('data', (d) => (log = (log + d).slice(-20000)))
process.on('exit', () => server.kill())
const { errors, go, on, picture, run, settled, size, tell, wait } = await import('./browser.mjs')
for (let i = 0; i < 200 && !(await fetch(`${HOME}/${first}`).then(() => true, () => false)); i++) await wait(100)

// ---- the database, and people in it ----
const filled = new Map() // table -> did it ever hold a row?
const rows = () => {
  const out = {}
  if (plan.mock) for (const [name, table] of Object.entries(mocked())) out[name] = table.rows.map((r) => JSON.stringify(r))
  else try {
    const db = new DatabaseSync(DB, { readOnly: true })
    for (const { name } of db.prepare("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").all())
      if (!['sessions', 'attempts'].includes(name)) out[name] = db.prepare(`SELECT * FROM "${name}"`).all().map((r) => JSON.stringify(r))
    db.close()
  } catch {} // no database yet
  for (const [t, r] of Object.entries(out)) if (t !== 'accounts') filled.set(t, filled.get(t) || r.length > 0)
  return out
}
const news = (before, after) => Object.fromEntries(Object.entries(after).map(([t, r]) => [t, r.length - (before[t]?.length ?? 0)]).filter(([, n]) => n > 0))
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
const untouched = (before, after) => Object.entries(before).every(([t, r]) => r.every((row) => after[t]?.includes(row)))

if (plan.login && plan.mock) await fetch(`${HOME}/${first}/login`).then((r) => r.text(), () => '')
else if (plan.login) {
  await fetch(`${HOME}/${first}/login`).then((r) => r.text(), () => '') // makes the tables
  try {
    const db = new DatabaseSync(DB, { timeout: 5000 })
    for (const who of ['account', 'other', 'staff', 'admin']) {
      const { lastInsertRowid } = db.prepare('INSERT INTO accounts (email, password, name, role) VALUES (?, ?, ?, ?)').run(`${who}@trial.example`, `none:${'0'.repeat(128)}`, `Trial ${who}`, who === 'admin' || who === 'staff' ? who : 'user')
      people[who] = randomBytes(32).toString('hex')
      db.prepare('INSERT INTO sessions (token, account_id, ends_at) VALUES (?, ?, ?)').run(createHash('sha256').update(people[who]).digest('hex'), lastInsertRowid, Date.now() + 3_600_000)
    }
    db.close()
  } catch (error) {
    problem('/login', `the login page must import from '@/lib/account-actions', so that lib/accounts.ts makes its tables (${error.message})`)
  }
}
async function be(who) {
  await tell('Network.clearBrowserCookies')
  if (people[who]) await tell('Network.setCookie', { name: 'session', value: people[who], url: HOME, httpOnly: true })
}

// ---- what a page says about itself ----
const LOOK = `(() => {
  const shown = (e) => e.offsetParent !== null || getComputedStyle(e).position === 'fixed'
  const wide = document.documentElement.clientWidth // innerWidth grows with what sticks out
  const inScroller = (e) => { for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) if (['auto', 'scroll', 'hidden', 'clip'].includes(getComputedStyle(p).overflowX)) return true; return false }
  const fields = (f) => [...f.querySelectorAll('input, select, textarea')].filter((e) => e.type !== 'hidden' && !e.disabled && e.name)
  return {
    path: location.pathname + location.search,
    status: performance.getEntriesByType('navigation')[0]?.responseStatus ?? 200,
    text: document.body.innerText,
    links: [...document.querySelectorAll('a[href]')].map((a) => a.getAttribute('href')).filter((h) => h.startsWith('/')),
    broken: [...document.images].filter((i) => i.complete && !i.naturalWidth).map((i) => i.getAttribute('src')),
    drawings: [...document.querySelectorAll('main [style*="/pictures/"]')].map((e) => e.getAttribute('style').match(/pictures\\/([\\w-]+?)(?:-colour)?\\.svg/)?.[1]),
    headings: document.querySelectorAll('h1').length,
    tooWide: [...document.querySelectorAll('body *')].filter((e) => shown(e) && !inScroller(e) && (e.getBoundingClientRect().right > wide + 1 || e.getBoundingClientRect().left < -1)).slice(0, 2).map((e) => '<' + e.tagName.toLowerCase() + ' class="' + String(e.getAttribute('class') ?? '').slice(0, 90) + '">'),
    forms: [...document.querySelectorAll('main form, [data-over] form')].filter(shown).map((f, at) => ({ at, method: f.getAttribute('method')?.toLowerCase() ?? 'post', button: (f.querySelector('button:not([type=button]), input[type=submit]')?.innerText ?? '').trim(),
      unnamed: [...f.querySelectorAll('input:not([type=hidden]):not([type=submit]), select, textarea')].filter((e) => !e.name && e.getAttribute('role') !== 'combobox').length, fields: fields(f).map((e) => e.name),
      nameless: fields(f).filter((e) => !e.labels?.length && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')).map((e) => e.name) })),
  }
})()`
/** Fills one form the way a visitor would; gives back what was typed. */
const FILL = (at, n) => `(() => {
  const form = [...document.querySelectorAll('main form, [data-over] form')].filter((e) => e.offsetParent !== null)[${at}], n = ${n}, typed = {}
  const day = new Date(Date.now() + 86400000 * (7 * n + 1)); while (day.getDay() !== 2) day.setDate(day.getDate() + 1)
  const iso = new Date(day - day.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
  const put = (e, v) => { Object.getOwnPropertyDescriptor(Object.getPrototypeOf(e), 'value').set.call(e, v); for (const k of ['input', 'change', 'blur']) e.dispatchEvent(new Event(k, { bubbles: true })); typed[e.name] = v }
  const between = (e, v) => (e.min && v < e.min ? e.min : e.max && v > e.max ? e.max : v)
  const done = new Set()
  for (const e of form.querySelectorAll('input, select, textarea')) {
    if (!e.name || e.disabled || e.type === 'hidden' || e.type === 'submit') continue
    const about = (e.name + ' ' + e.id + ' ' + (e.autocomplete ?? '')).toLowerCase()
    if (e.type === 'radio') { if (!done.has(e.name)) { done.add(e.name); const free = [...form.elements[e.name].length ? form.elements[e.name] : [form.elements[e.name]]].find((r) => !r.disabled); if (free) { free.click(); typed[e.name] = free.value } } }
    else if (e.type === 'checkbox') { if (!e.checked) e.click(); typed[e.name] = 'on' }
    else if (e.tagName === 'SELECT') { const o = [...e.options].find((o) => o.value && !o.disabled); if (o) put(e, o.value) }
    else if (e.type === 'file') continue
    else if (e.type === 'email' || about.includes('mail')) put(e, 'trial' + n + '@example.com')
    else if (e.type === 'password') put(e, 'Trial-9-words')
    else if (e.type === 'tel' || about.includes('phone')) put(e, '06123456' + String(10 + n))
    else if (e.type === 'date') put(e, between(e, iso))
    else if (e.type === 'datetime-local') put(e, between(e, iso + 'T10:00'))
    else if (e.type === 'time') put(e, between(e, '10:00'))
    else if (e.type === 'month') put(e, iso.slice(0, 7))
    else if (e.type === 'number' || e.type === 'range') put(e, String(Math.min(Number(e.max || 1e9), Math.max(Number(e.min || 1), 1))))
    else if (e.type === 'url') put(e, 'https://example.com')
    else put(e, (e.tagName === 'TEXTAREA' ? 'Trial text number ' + n + ', long enough to be a real message.' : 'Trial ' + n).slice(0, e.maxLength > 0 ? e.maxLength : 200))
  }
  return typed
})()`
const TO_BUTTON = (at) => `[...document.querySelectorAll('main form, [data-over] form')].filter((e) => e.offsetParent !== null)[${at}]?.querySelector('button:not([type=button]), input[type=submit]')?.scrollIntoView({ block: 'center', behavior: 'instant' })`
const SEND = (at) => `(() => { const f = [...document.querySelectorAll('main form, [data-over] form')].filter((e) => e.offsetParent !== null)[${at}]; const b = f.querySelector('button:not([type=button]), input[type=submit]'); if (!b) return 'no button'; if (b.disabled) return 'the button is switched off'; if (!f.noValidate && !f.checkValidity()) return 'the browser refuses: ' + [...f.elements].filter((e) => !e.checkValidity?.()).map((e) => e.name + ' (' + e.validationMessage + ')').join(', '); b.click(); return '' })()`

/** Choices whose round button is hidden and that look the same when they are chosen. */
const UNMARKED = (at) => `(async () => {
  const form = [...document.querySelectorAll('main form, [data-over] form')].filter((e) => e.offsetParent !== null)[${at}], groups = new Map(), found = []
  for (const e of form.querySelectorAll('input[type=radio], input[type=checkbox]')) if (e.name && !e.disabled && e.labels?.length && !groups.has(e.name)) groups.set(e.name, e)
  const rest = () => new Promise((d) => setTimeout(d, 350))
  const look = (e) => [e.labels[0], ...e.labels[0].querySelectorAll('*')].filter((x) => x !== e).map((x) => { const s = getComputedStyle(x); return [s.backgroundColor, s.borderTopColor, s.borderTopWidth, s.color, s.boxShadow, s.outlineStyle + s.outlineColor, s.fontWeight, s.opacity, s.display, s.visibility].join() }).join('|')
  for (const [name, e] of groups) {
    const box = e.getBoundingClientRect(), style = getComputedStyle(e)
    if (e.checked || (box.width > 4 && style.opacity > 0.1 && style.appearance !== 'none')) continue // the browser shows it itself
    const before = look(e)
    e.click(); e.blur(); await rest()
    if (e.checked && look(e) === before) found.push(name)
  }
  return found
})()`
/** A choice with a search in it opens a list: the first one that fits is taken. */
const PICK = (at) => `(async () => {
  const form = [...document.querySelectorAll('main form, [data-over] form')].filter((e) => e.offsetParent !== null)[${at}]
  for (const e of form?.querySelectorAll('input[role=combobox]') ?? []) {
    if (e.value || e.disabled) continue
    e.focus(); e.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))
    for (let i = 0; i < 20 && !document.querySelector('[role=option]'); i++) await new Promise((d) => setTimeout(d, 50))
    document.querySelector('[role=option]')?.click()
    await new Promise((d) => setTimeout(d, 100))
  }
})()`
/** A form in steps: "next" until the button that sends is there. */
const NEXT = (at) => `(async () => {
  const form = [...document.querySelectorAll('main form, [data-over] form')].filter((e) => e.offsetParent !== null)[${at}]
  for (let i = 0; i < 9 && form?.querySelector('[data-next]'); i++) { form.querySelector('[data-next]').click(); await new Promise((d) => setTimeout(d, 80)) }
})()`
/** What the page says after a form was sent, and whether the visitor sees it without scrolling. */
const SAID = `(() => {
  const all = [...document.querySelectorAll('main [role=alert], main [role=status], main [aria-live], main output, [data-over] [role=alert], [data-over] [role=status], [data-over] [data-said]')].filter((e) => e.innerText?.trim() && e.offsetParent !== null)
  const seen = all.filter((e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight })
  return { text: all.map((e) => e.innerText.trim()).join(' / ').slice(0, 200), seen: seen.length > 0 }
})()`
/** The fields that no longer hold what was typed. */
const LOST = (at, typed) => `(() => {
  const form = [...document.querySelectorAll('main form, [data-over] form')].filter((e) => e.offsetParent !== null)[${at}], typed = ${JSON.stringify(typed)}
  if (!form) return []
  return Object.keys(typed).filter((k) => { const e = form.elements[k]; return e && e.type !== 'password' && e.type !== 'checkbox' && e.value !== typed[k] })
})()`

// ---- the requests of the forms: let through, or caught to be sent by hand ----
let caught = null
let catching = false
await tell('Fetch.enable', { patterns: [{ urlPattern: `${HOME}/*`, requestStage: 'Request' }] })
on('Fetch.requestPaused', ({ requestId, request }) => {
  if (request.method === 'POST' && catching) {
    const bytes = (request.postDataEntries ?? []).map((e) => Buffer.from(e.bytes ?? '', 'base64'))
    caught = { url: request.url, headers: request.headers, body: bytes.length ? Buffer.concat(bytes) : Buffer.from(request.postData ?? '') }
    tell('Fetch.failRequest', { requestId, errorReason: 'Aborted' })
  } else tell('Fetch.continueRequest', { requestId })
})
const send = (request, who) => new Promise((done) => {
  const headers = Object.fromEntries(Object.entries(request.headers).filter(([k]) => !/^(cookie|content-length|host)$/i.test(k)))
  const r = http.request(request.url, { method: 'POST', headers: { ...headers, Origin: HOME, 'Content-Length': request.body.length, ...(people[who] ? { Cookie: `session=${people[who]}` } : {}) } }, (a) => {
    a.resume()
    a.on('end', () => done(a.statusCode))
  })
  r.on('error', () => done(0))
  r.end(request.body)
})

// ---- 2 pages ----
const known = new Map() // path without its language -> who sees it
const named = (path) => path.replace(/^\/[a-z]{2}(?=\/|$)/, '').replace(/[?#].*$/, '') || '/'
const pattern = (path) => named(path).replace(/\/(?:\d+|[0-9a-f-]{12,})(?=\/|$)/g, '/[id]')
for (const p of plan.pages) if (!p.path.includes('[')) known.set(p.path, p.who)
const whoOf = (path) => plan.pages.find((p) => p.path === pattern(path) || pattern(p.path.replace(/\[\w+\]/g, '1')) === pattern(path))?.who

function judge(page, path, who) {
  const where = path === '/' ? 'the home page /' : path
  if (page.status >= 500 || /Application error|Internal Server Error/.test(page.text)) {
    const why = log.split('\n').filter((l) => /Error|at .*\/(?:app|lib|components)\//.test(l)).slice(-6).join('\n')
    problem(where, `crashes (seen as ${who}). ${why.slice(0, 700)}`)
    return false
  }
  if (page.status === 404) return false
  const holes = page.text.match(/\b(?:undefined|NaN|\[object Object\]|Invalid Date)\b|\b[a-z]+(?:\.[a-z]+[A-Z]?\w*){1,3}\b(?=\s|$)/g)?.filter((w) => !/\.(?:com|ma|fr|net|org|example|js)$/.test(w))
  if (holes?.length) problem(where, `shows "${holes[0]}" to the visitor instead of a text`)
  for (const src of page.broken) problem(where, `the picture ${src} isn't there`)
  if (page.headings !== 1) problem(where, `has ${page.headings} <h1>, it must be exactly one`)
  for (const e of errors.filter((e) => !/favicon|Failed to load resource|net::ERR/.test(e)).slice(0, 2)) problem(where, `an error in the browser: ${e}`)
  for (const f of page.forms) {
    if (f.unnamed) problem(where, `the form "${f.button}" has a field without a name attribute`)
    for (const name of f.nameless) problem(where, `the field "${name}" has no <label htmlFor>`)
  }
  return true
}
/** Forms that wait in a window: every kind of button that opens one is pressed, so that they are tried like the others. */
const OPEN = `(() => { const kinds = new Map(); for (const b of document.querySelectorAll('main button[aria-haspopup=dialog]')) if (!kinds.has(b.innerText.trim())) kinds.set(b.innerText.trim(), b); for (const b of [...kinds.values()].slice(0, 6)) b.click(); return kinds.size })()`
const fillIt = async (at, n) => {
  const typed = await run(FILL(at, n))
  await run(PICK(at))
  return typed
}
const sendIt = async (at) => {
  await run(NEXT(at))
  return await run(SEND(at))
}
async function visit(path, who, language = first, open = true) {
  await be(who)
  await go(`${HOME}/${language}${path === '/' ? '' : path}`)
  if (open && (await run(OPEN))) await wait(250)
  return (await run(LOOK)) ?? { status: 500, text: '', links: [], forms: [], broken: [], tooWide: [], drawings: [], headings: 1, path: '' }
}
async function walk() {
  const done = new Set()
  for (let round = 0; round < 40; round++) {
    const next = [...known].find(([p]) => !done.has(p))
    if (!next) break
    const [path] = next
    done.add(path)
    let who = next[1] ?? whoOf(path) ?? 'everyone'
    let page = await visit(path, who)
    if (!plan.pages.some((p) => p.path === path) && !whoOf(path) && plan.login)
      for (const more of ['account', 'staff', 'admin']) if (page.status === 404 || named(page.path) !== path) page = await visit(path, (who = more))
    known.set(path, who)
    if (page.status === 404 || (named(page.path) !== path && !['/login', '/register'].includes(path))) {
      problem(path, page.status === 404 ? `isn't there (404, seen as ${who}), but it is in the plan or something links to it` : `sends ${who} away to ${named(page.path)}`)
      known.set(path, 'nobody')
      continue
    }
    judge(page, path, who)
    for (const link of page.links) if (![...known.keys()].some((p) => pattern(p) === pattern(link)) && !/\.\w+$/.test(link)) known.set(named(link), undefined)
  }
}
await size(1280, 720) // a laptop
await walk()

// ---- 3, 4 and 5: every form ----
const tried = new Set()
const ruleOf = (added) => plan.rules.filter((r) => r.fields.length && added[r.table])
let n = 0
async function forms(path, who) {
  let page = await visit(path, who)
  if (page.status !== 200) return
  if (path.includes('?')) judge(page, path, who)
  for (const form of page.forms) {
    const key = `${pattern(path)} ${form.fields.join()} ${form.button}`
    if (tried.has(key)) continue
    tried.add(key)
    if (tried.size > 25) return
    const where = `${path}, form "${form.button || form.fields[0] || 'without a button'}"`
    if (form.method === 'get') { // a choice before the real form: a day, a search
      await fillIt(form.at, ++n)
      await sendIt(form.at)
      await settled()
      const then = named(await run('location.pathname')) + (await run('location.search'))
      if (then !== path) await forms(then, who)
      page = await visit(path, who)
      continue
    }
    const login = named(path) === '/login'
    if (login) continue // tried below, with a real account
    // caught first: sent by strangers, then six times at once by the right one
    await visit(path, who)
    const typed = await fillIt(form.at, ++n)
    await wait(250)
    caught = null
    catching = true
    const refused = await sendIt(form.at)
    for (let i = 0; i < 30 && !caught && !refused; i++) await wait(100)
    catching = false
    if (refused || !caught) {
      problem(where, `could not be sent: ${refused || 'nothing went to the server'}. Filled in: ${JSON.stringify(typed)}`)
      continue
    }
    const request = caught
    let before = rows()
    if (who !== 'everyone') {
      await send(request, 'everyone')
      if (!same(before, rows())) problem(where, 'a stranger who is not logged in can send it and change data. The action itself must begin with await requireAccount(), requireStaff() or requireAdmin()')
      else found.tested.push(`${where}: a stranger can't use it`)
      before = rows()
      if (who === 'admin' || who === 'staff') {
        for (const less of who === 'admin' ? ['account', 'staff'] : ['account']) {
          await send(request, less)
          if (!same(before, rows())) problem(where, `${less === 'staff' ? 'somebody who only works there' : 'every visitor with an account'} can send it and change data. The action must begin with await ${who === 'admin' ? 'requireAdmin' : 'requireStaff'}()`)
          before = rows()
        }
      } else if (Object.values(before).some((r) => r.length) && !form.fields.length) {
        await send(request, 'other')
        if (!untouched(before, rows())) problem(where, `another person can change or remove somebody else's row with it. The ${plan.mock ? 'function in lib/data' : 'SQL'} must also ask for account_id = the id of who is logged in`)
        else found.tested.push(`${where}: other people can't touch it`)
      }
      before = rows()
    }
    const register = named(path) === '/register'
    await Promise.all(Array.from({ length: form.fields.length && !register ? 6 : 1 }, () => send(request, register ? 'everyone' : who)))
    await wait(200)
    const added = news(before, rows())
    const changed = !same(before, rows())
    for (const rule of ruleOf(added)) {
      if (added[rule.table] > 1) problem(where, `the rule "${rule.say}" is broken: the same thing sent six times at the same moment was saved ${added[rule.table]} times`)
      else found.tested.push(`${rule.say}: sent six times at the same moment, saved once`)
    }
    // and once by hand, to see what the visitor sees
    await visit(path, who)
    for (const name of (await run(UNMARKED(form.at))) ?? []) problem(where, `the choice "${name}" doesn't show what is chosen: its round button is hidden, and the label looks the same before and after. Give the label has-checked:border-accent has-checked:bg-accent has-checked:text-on-accent (and no text colour of its own on what is inside)`)
    await visit(path, who)
    const again = await fillIt(form.at, ++n)
    await wait(250)
    await run(NEXT(form.at))
    await run(TO_BUTTON(form.at)) // where the visitor is when he clicks
    before = rows()
    const no = await sendIt(form.at)
    for (let i = 0; i < 30 && same(before, rows()) && !no; i++) await wait(100)
    await settled()
    const after = await run(LOOK)
    if (!changed && same(before, rows())) {
      const said = await run(`[...document.querySelectorAll('[role=alert], [role=status], [aria-live]')].map((e) => e.innerText.trim()).filter(Boolean).join(' / ')`)
      problem(where, `was sent, but nothing was saved. Filled in: ${JSON.stringify(again)}. The page said: "${said || 'nothing'}"`)
    } else {
      found.tested.push(`${where}: sent, and the data is there`)
      if (after) judge(after, named(after.path), who)
      if (after && form.fields.length && named(after.path) === named(path) && !register) {
        const said = await run(SAID)
        if (!said?.text) problem(where, 'was saved, but the page says nothing about it. Show what happened in an element with role="status", right above the button')
        else if (!said.seen) problem(where, `says "${said.text}" where the visitor doesn't see it: he stands at the button at the end of the form. Put that message right above the button`)
      }
      if (ruleOf(news(before, rows())).length && !no) { // the same once more: refused, and what he typed must still be there
        await visit(path, who)
        before = rows()
        const third = await fillIt(form.at, n)
        await wait(250)
        await run(TO_BUTTON(form.at))
        if (!(await sendIt(form.at))) {
          await wait(500)
          await settled()
          const lost = same(before, rows()) && named(await run('location.pathname')) === named(path) ? await run(LOST(form.at, third)) : []
          if (lost?.length) problem(where, `after "${((await run(SAID))?.text ?? '').slice(0, 80) || 'a refusal'}" the visitor must type everything again: ${lost.join(', ')} came back empty. The action gives the typed values back in its state (values), and each field gets them as defaultValue, a round button as defaultChecked`)
          else if (same(before, rows())) found.tested.push(`${where}: refused the second time, and what was typed is still there`)
        }
      }
    }
    page = await visit(path, who)
  }
}
for (let round = 0; round < 2; round++) for (const [path, who] of [...known]) if (who && who !== 'nobody') await forms(path, who) // twice: the first round makes the rows whose buttons the second one tries

if (plan.login) {
  const page = await visit('/login', 'everyone')
  const form = page.forms.find((f) => f.fields.includes('password'))
  if (!form) problem('/login', 'has no form with the fields email and password')
  else {
    await be('everyone')
    await go(`${HOME}/${first}/register`)
    await fillIt(0, 99)
    await sendIt(0)
    await settled()
    await be('everyone')
    await go(`${HOME}/${first}/login`)
    await fillIt(form.at, 99)
    await sendIt(form.at)
    for (let i = 0; i < 40 && named(await run('location.pathname')) === '/login'; i++) await wait(100)
    if (named(await run('location.pathname')) === '/login') problem('/login', 'somebody who has just registered can not log in')
    else found.tested.push('register, log out and log in again')
  }
}
for (const rule of plan.rules.filter((r) => r.fields.length)) {
  let kept = []
  if (plan.mock) {
    const table = mocked()[rule.table]
    kept = table?.once ?? []
    if (!table) problem('the mocked data', `no page ever uses "${rule.table}", the plan names it`)
  } else try {
    const db = new DatabaseSync(DB, { readOnly: true })
    kept = db.prepare(`PRAGMA index_list("${rule.table}")`).all().filter((i) => i.unique).map((i) => db.prepare(`PRAGMA index_info("${i.name}")`).all().map((c) => c.name))
    if (!db.prepare("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?").get(rule.table)) problem('the database', `there is no table "${rule.table}", the plan names it`)
    db.close()
  } catch {}
  if (!kept.some((columns) => columns.length && columns.every((c) => rule.fields.includes(c)))) problem(plan.mock ? 'the mocked data' : 'the database', `nothing holds the rule "${rule.say}": ` + (plan.mock ? `mock('${rule.table}', ...) in lib/data/${rule.table}.ts needs [[${rule.fields.map((f) => `'${f}'`).join(', ')}]] as its last part` : `the table ${rule.table} needs a UNIQUE index on (${rule.fields.join(', ')})`))
  if (!found.tested.some((t) => t.startsWith(rule.say))) found.untested.push(rule.say)
}

// A table nothing ever fills: then a list to choose from is empty, and the form that needs it never shows. Such a site opens well and is of no use.
rows()
const empty = [...filled].filter(([, ever]) => !ever).map(([t]) => t)
if (empty.length && plan.mock) problem('the mocked data', `${empty.map((t) => `"${t}"`).join(' and ')} never held a row: put believable first rows into mock(...) in lib/data`)
else if (empty.length) {
  // The table the others point at (bookings.service_id -> services) is the one to begin with: the rest waits for it.
  let first = ''
  try {
    const db = new DatabaseSync(DB, { readOnly: true })
    const points = [...filled.keys()].flatMap((t) => db.prepare(`PRAGMA table_info("${t}")`).all().map((c) => c.name).filter((c) => c.endsWith('_id')).map((c) => c.slice(0, -3)))
    first = empty.find((t) => points.some((p) => [p, `${p}s`, `${p}es`, p.replace(/y$/, 'ies')].includes(t))) ?? ''
    db.close()
  } catch {}
  problem('the database', `${empty.map((t) => `"${t}"`).join(' and ')} still hold${empty.length > 1 ? '' : 's'} no row, so the site can't be used for what it is made for. ` +
    (first ? `The cause is "${first}": a visitor chooses from it, and nothing ever puts a row in it. Repair it in lib/data/${first}.ts: right after its CREATE TABLE, put the first rows in when the table is empty, the same entries the home page shows. `
      : 'Look which of them a visitor only chooses from (services, rooms, kinds): its file lib/data/<table>.ts must put the first rows in when the table is empty, the same entries the home page shows. ') +
    "For a hotel that is: if (!get('SELECT id FROM rooms LIMIT 1')) for (const [name, beds] of [['Garden room', 2], ['Family room', 4]] as const) run('INSERT INTO rooms (name, beds) VALUES (?, ?)', name, beds). " +
    'A test in lib/data that expects an empty table is then wrong: repair it. The other tables fill by themselves once their form has something to choose from')
}

// ---- 5 pages that are not for everybody ----
await walk()
for (const [path, who] of known) {
  if (!RANK.includes(who) || who === 'everyone') continue
  for (const stranger of RANK.slice(0, RANK.indexOf(who))) {
    const page = await visit(path, stranger)
    if (page.status === 200 && named(page.path) === path) problem(path, `is only for ${{ admin: 'the owner of the site', staff: 'who works there', account: 'who is logged in' }[who]}, but ${{ everyone: 'a stranger', account: 'every account', staff: 'somebody who only works there' }[stranger]} can open it`)
  }
  if (who === 'account' && path !== '/account') {
    const mine = (await visit(path, 'account')).text.match(/Trial \d+\b/g) ?? []
    const other = (await visit(path, 'other')).text.match(/Trial \d+\b/g) ?? []
    if (mine.some((t) => other.includes(t))) problem(path, "shows one person's rows to another person")
  }
}

// ---- 6 pictures ----
mkdirSync('.trial/pictures', { recursive: true })
const shown = new Set()
for (const [path, who] of known) {
  if (!who || who === 'nobody' || shown.has(pattern(path)) || shown.size >= 14) continue
  shown.add(pattern(path))
  for (const [language, width] of [[first, 1440], [first, 390], ...(plan.languages.includes('ar') ? [['ar', 390], ['ar', 1440]] : [])]) {
    await size(width, width < 600 ? 844 : 900)
    const page = await visit(path, who, language, false)
    if (page.status !== 200) continue
    if (page.tooWide.length) problem(path, `is wider than the screen at ${width} px${language === 'ar' ? ' in Arabic' : ''}: ${page.tooWide.join(' ')}`)
    if (language === 'ar' && width > 600) continue // only looked at by code
    const file = `.trial/pictures/${(pattern(path).replace(/[^\w]+/g, '-').replace(/^-|-$/g, '') || 'home')}-${language}-${width}.jpg`
    writeFileSync(file, await picture())
    found.pictures.push({ path, language, width, file })
  }
  if (path === '/') { // the menu may not push the page down
    await size(390, 844)
    await visit(path, who)
    const moved = await run(`(async () => { const m = document.querySelector('main'); const a = m.getBoundingClientRect().top; const b = [...document.querySelectorAll('header button[aria-expanded]')].find((e) => e.offsetParent); if (!b) return 'none'; b.click(); await new Promise((d) => setTimeout(d, 400)); return m.getBoundingClientRect().top - a })()`)
    if (moved === 'none') problem('the header', 'has no menu button on a phone: use <Navbar> or <Menu> of components/site')
    else if (Math.abs(moved ?? 0) > 1) problem('the header', 'the open menu pushes the page down')
  }
}
found.pages = [...known].filter(([, who]) => who && who !== 'nobody').map(([path, who]) => ({ path, who }))
end()
