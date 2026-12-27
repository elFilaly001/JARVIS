// What the project's OWN TypeScript says about one file, for filecheck.py.
//   node file_errors.cjs <node_modules/typescript> <folder with tsconfig.json, or ""> <file> [new]     -> JSON on stdout
// With "new", the text on stdin is looked at in place of the file on disk: a repair is tried before anything is written. It only reads; nothing of the project is run.
// Without a folder only the grammar is checked (missing brackets and the like).
const fs = require('fs')
const path = require('path')
const ts = require(process.argv[2])
const [home, file, isNew] = [process.argv[3], path.resolve(process.argv[4]), process.argv[5] === 'new']
const text = isNew ? fs.readFileSync(0, 'utf8') : ts.sys.readFile(file)

const words = (message) => { // the first line says what is wrong, the deepest one what really differs
  const rows = ts.flattenDiagnosticMessageText(message, '\n').split('\n').map((r) => r.trim()).filter(Boolean)
  return [rows[0], ...rows.slice(1).slice(-2)].join(' ').slice(0, 420)
}
const missed = (d) => (d.relatedInformation || []).some((r) => r.code === 2773) // "Did you forget to use 'await'?"
const show = (d, syntax, hint) => {
  const src = d.file, at = src.getLineAndCharacterOfPosition(d.start || 0)
  return { line: at.line + 1, code: d.code, text: words(d.messageText), syntax, await: missed(d), word: src.text.slice(d.start, d.start + Math.min(d.length || 1, 60)).split('\n')[0], row: src.text.split('\n')[at.line].trim().slice(0, 200), hint: hint || '' }
}

if (!home) {
  const kind = /\.[cm]?tsx?$/.test(file) ? (file.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS) : ts.ScriptKind.JSX
  const src = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, kind)
  console.log(JSON.stringify({ seen: true, errors: src.parseDiagnostics.map((d) => show({ ...d, file: src }, true)), others: [] }))
  process.exit(0)
}

const refuse = (d) => { throw new Error(words(d.messageText)) }
const config = ts.getParsedCommandLineOfConfigFile(path.join(home, 'tsconfig.json'), { noEmit: true, incremental: false, composite: false, tsBuildInfoFile: undefined }, { ...ts.sys, onUnRecoverableConfigFileDiagnostic: refuse })
const host = ts.createCompilerHost(config.options, true)
const same = (f) => path.resolve(f) === file || (fs.existsSync(f) && fs.realpathSync(f) === fs.realpathSync(file))
const read = host.readFile
host.readFile = (f) => (path.basename(f) === path.basename(file) && same(f) ? text : read(f))
const program = ts.createProgram(config.fileNames, config.options, host)
const checker = program.getTypeChecker()
const mine = program.getSourceFiles().filter((s) => !s.fileName.includes('/node_modules/') && !s.fileName.includes('/.next/') && !program.isSourceFileFromExternalLibrary(s))
const rel = (f) => path.relative(home, f)

// Which file of the project, or which library it uses, exports a name.
function home_(name) {
  const lib = (f) => { const m = /.*\/node_modules\/(?:@types\/)?((?:@[^/]+\/)?[^/]+)\//.exec(f); return m && m[1] }
  const imported = new Set(mine.flatMap((s) => (s.imports || []).map((i) => i.text)))
  try { for (const d of Object.keys(JSON.parse(fs.readFileSync(path.join(home, 'package.json'), 'utf8')).dependencies || {})) imported.add(d) } catch {} // also what no other file uses yet
  const from_ = new Set()
  for (const s of [...mine, ...program.getSourceFiles().filter((s) => imported.has(lib(s.fileName)))]) {
    const symbol = !same(s.fileName) && checker.getSymbolAtLocation(s)
    if (!symbol || !checker.getExportsOfModule(symbol).some((e) => e.name === name)) continue
    const from = mine.includes(s) ? rel(s.fileName) : lib(s.fileName)
    if (from !== 'typescript') from_.add(from)
  }
  return [...from_].sort((a, b) => (b === name.toLowerCase()) - (a === name.toLowerCase()) || (b === 'react') - (a === 'react'))[0]
}

// What the project really has at that spot: names, not advice.
function facts(src, d) {
  let node = src
  const find = (n) => { if (n.getStart(src) <= d.start && d.start < n.getEnd()) { node = n; ts.forEachChild(n, find) } }
  find(src)
  const up = (test) => { let n = node; while (n && !test(n)) n = n.parent; return n }
  if (missed(d)) { // which value it is, and where it was made: he wrote "await store.get()" where "await cookies()" was meant
    const what = up((n) => ts.isPropertyAccessExpression(n) || ts.isCallExpression(n))
    const value = what && what.expression, symbol = value && ts.isIdentifier(value) && checker.getSymbolAtLocation(value)
    const made = symbol && symbol.valueDeclaration, at = made && made.getSourceFile()
    const where = made && at === src ? `, and it was made in line ${src.getLineAndCharacterOfPosition(made.getStart(src)).line + 1}: ${src.text.split('\n')[src.getLineAndCharacterOfPosition(made.getStart(src)).line].trim().slice(0, 160)}` : ''
    return `${value ? `\u201c${value.getText(src).slice(0, 80)}\u201d` : 'the value there'} is a Promise, its value comes only later${where}. TypeScript itself asks about that value: ${words(d.relatedInformation.find((r) => r.code === 2773).messageText)}`
  }
  const names = (type) => type.getProperties().map((p) => p.name).filter((n) => !n.startsWith('__')).slice(0, 25).join(', ')
  if ([2339, 2551, 2353, 2561].includes(d.code)) {
    const access = up(ts.isPropertyAccessExpression)
    const object = up(ts.isObjectLiteralExpression)
    const type = [2339, 2551].includes(d.code) ? access && checker.getTypeAtLocation(access.expression) : object && checker.getContextualType(object)
    const has = type && names(type)
    const on = type && type.symbol && type.symbol.name
    if (['EventTarget', 'Element', 'HTMLElement', 'Node'].includes(on) || (type && type.isUnionOrIntersection() && type.types.some((t) => t.symbol && t.symbol.name === 'EventTarget'))) {
      const dom = program.getSourceFiles().find((s) => s.fileName.endsWith('lib.dom.d.ts')) // which elements of a page do have it
      const own = (dom ? dom.statements : []).filter((s) => ts.isInterfaceDeclaration(s) && /^HTML\w+Element$/.test(s.name.text) && s.members.some((m) => m.name && m.name.getText(dom) === node.getText(src))).map((s) => s.name.text)
      if (own.length) return `${node.getText(src)} belongs to ${own.slice(0, 6).join(', ')}; ${on || 'this type'} is only the general type of what the event came from, so say which element it is before you use it: const name = event.target as ${own[0]}`
    }
    return has ? `that type has only: ${has}` : ''
  }
  if ([2554, 2555, 2345, 2769].includes(d.code)) {
    const call = up((n) => ts.isCallExpression(n) || ts.isNewExpression(n))
    const first = call && call.arguments && call.arguments[0]
    const effect = call && /(^|\.)use(Layout|Insertion)?Effect$/.test(call.expression.getText(src)) && call.expression.getText(src).split('.').pop()
    if (effect && first && (ts.isArrowFunction(first) || ts.isFunctionExpression(first)) && (first.modifiers || []).some((m) => m.kind === ts.SyntaxKind.AsyncKeyword)) { // "not assignable to EffectCallback" says nothing about the cause (2026-12-25)
      const line = (n) => src.getLineAndCharacterOfPosition(n).line + 1
      const waits = []
      ;(function look(n) { if (ts.isAwaitExpression(n)) waits.push(line(n.getStart(src))); if (n === first || !ts.isFunctionLike(n)) ts.forEachChild(n, look) })(first)
      const back = first.body && ts.isBlock(first.body) && first.body.statements.find((s) => ts.isReturnStatement(s) && s.expression)
      return `the function given to ${effect} in line ${line(first.getStart(src))} is async, so it gives a Promise back, and ${effect} takes only nothing or a clean-up function. That function itself can't be async. What waits (line ${[...new Set(waits)].join(', ')}) belongs in an async function of its own INSIDE it, which is called right after it is made. The shape, for another case: ${effect}(() => { ${back ? 'const listener = listen()  async' : 'async'} function start() { const answer = await ask(); setAnswer(answer) }  start()${back ? '  return () => listener.stop()' : ''} }, [])` + (back ? `. The clean-up in line ${line(back.getStart(src))} (${back.getText(src).split('\n')[0].slice(0, 80)}) stays outside that inner function, as the last thing of the effect; what it needs is made before the inner function` : '')
    }
    const how = call && checker.getResolvedSignature(call)
    return how ? `it is called like this: ${call.expression.getText(src)}${checker.signatureToString(how).slice(0, 260)}` : ''
  }
  if ([2305, 2614, 1192, 2724, 2613].includes(d.code)) {
    const from = up((n) => ts.isImportDeclaration(n) || ts.isExportDeclaration(n))
    const symbol = from && from.moduleSpecifier && checker.getSymbolAtLocation(from.moduleSpecifier)
    const parts = (n) => n.split(/(?=[A-Z])|_/).map((p) => p.toLowerCase())
    const wanted = parts(src.text.slice(d.start, d.start + d.length))
    const near = (n) => parts(n).filter((p) => wanted.includes(p)).length // the names most like the one he wanted come first
    const has = symbol ? checker.getExportsOfModule(symbol).map((s) => s.name).sort((a, b) => near(b) - near(a)).slice(0, 30).join(', ') : ''
    const other = ts.isIdentifier(node) && home_(node.text)
    return other ? `${node.text} is exported by ${other}, not by that module` : has ? `that module exports: ${has} (default means import it without braces)` : ''
  }
  if ([2304, 2552, 2686, 2503].includes(d.code) && ts.isIdentifier(node)) {
    const best = home_(node.text)
    if (best) return `${node.text} is exported by ${best}, and this file does not import it` + (/^[@\w-]+(\/[\w-]+)?$/.test(best) && !/\.\w+$/.test(best) && !fs.existsSync(path.join(home, best)) ? `: import { ${node.text} } from '${best}'` : '')
    if (/^set[A-Z]/.test(node.text) && src.fileName.endsWith('x')) return `by its name it is what a useState gives: const [${node.text[3].toLowerCase()}${node.text.slice(4)}, ${node.text}] = useState(...) as the first line inside the component`
  }
  if (d.code === 2307 || d.code === 2834 || d.code === 2835) {
    const want = path.basename((/'([^']+)'/.exec(words(d.messageText)) || [])[1] || '').replace(/\.\w+$/, '').toLowerCase()
    const like = mine.map((s) => rel(s.fileName)).filter((f) => want && path.basename(f).toLowerCase().replace(/\.\w+$/, '') === want)
    return like.length ? `a file of that name is here: ${like.slice(0, 3).join(', ')} (this file is ${rel(file)})` : ''
  }
  const told = (d.relatedInformation || []).filter((r) => r.file && !r.file.fileName.includes('/node_modules/')).slice(0, 2)
    .map((r) => { const l = r.file.getLineAndCharacterOfPosition(r.start).line; return `${rel(r.file.fileName)} line ${l + 1}: ${r.file.text.split('\n')[l].trim().slice(0, 160)}` })
  return told.join(' | ')
}

const src = mine.find((s) => same(s.fileName))
const real = (list) => list.filter((d) => d.category === ts.DiagnosticCategory.Error && d.file)
const errors = !src ? [] : [...real(program.getSyntacticDiagnostics(src)).map((d) => show(d, true)), ...real(program.getSemanticDiagnostics(src)).map((d) => { let h = ''; try { h = facts(src, d) } catch {} return show(d, false, h) })]
// <form> has an index signature: form.anything is "any", and a call that does not exist is never reported.
if (src) (function walk(n) {
  if (ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression)) {
    const type = checker.getTypeAtLocation(n.expression.expression), name = n.expression.name
    if (type.symbol && type.symbol.name === 'HTMLFormElement' && !checker.getPropertyOfType(type, name.text))
      errors.push(show({ file: src, start: name.getStart(src), length: name.text.length, code: 0, messageText: `Property '${name.text}' does not exist on type 'HTMLFormElement'.` }, false))
  }
  ts.forEachChild(n, walk)
})(src)
const others = mine.filter((s) => s !== src).flatMap((s) => real([...program.getSyntacticDiagnostics(s), ...program.getSemanticDiagnostics(s)]).map((d) => ({ file: rel(s.fileName), text: words(d.messageText), line: s.getLineAndCharacterOfPosition(d.start || 0).line + 1 })))
const own = new Set() // the types of the project itself: nobody else can know them
for (const s of mine) (function walk(n) {
  if ((ts.isTypeAliasDeclaration(n) || ts.isInterfaceDeclaration(n) || ts.isClassDeclaration(n) || ts.isEnumDeclaration(n)) && n.name) own.add(n.name.text)
  ts.forEachChild(n, walk)
})(s)
const said = errors.map((e) => e.text).join(' ')
// Names in the errors that no library knows are the user's own: they say nothing about another file, and nobody else may hear them.
const libs = program.getSourceFiles().filter((s) => !mine.includes(s) && s.identifiers)
const quoted = new Set([...said.matchAll(/'([^']+)'/g)].flatMap((m) => m[1].match(/[A-Za-z_$][\w$]*/g) || []))
const names_ = [...quoted].filter((n) => ts.stringToToken?.(n) === undefined && !libs.some((s) => s.identifiers.has(n)))
console.log(JSON.stringify({ seen: !!src, errors, private: names_, others: others.slice(0, 200), own: [...own].filter((n) => said.includes(`'${n}`)) }))
