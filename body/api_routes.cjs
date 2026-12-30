// The endpoints of a NestJS back end, read by the project's OWN TypeScript, for endpoints.py and flaws.py.
//   node api_routes.cjs <node_modules/typescript> <folder of the back end>     -> JSON on stdout
// It only reads the files: nothing of the project is run.
const fs = require('fs')
const path = require('path')
const ts = require(process.argv[2])
const root = path.resolve(process.argv[3])
const VERBS = { Get: 'GET', Post: 'POST', Put: 'PUT', Patch: 'PATCH', Delete: 'DELETE', All: 'GET', Head: 'HEAD', Options: 'OPTIONS' }

const files = []
const walk = (dir) => {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (/^(?:\.|node_modules$|dist$|build$|generated$|coverage$|test$)/.test(e.name)) continue
    const at = path.join(dir, e.name)
    if (e.isDirectory()) walk(at)
    else if (/\.ts$/.test(e.name) && !/\.(?:spec|test|e2e-spec|d)\.ts$/.test(e.name) && fs.statSync(at).size < 200000) files.push(ts.createSourceFile(at, fs.readFileSync(at, 'utf8'), ts.ScriptTarget.Latest, true))
  }
}
walk(fs.existsSync(path.join(root, 'src')) ? path.join(root, 'src') : root)

const marks = (node) => ((ts.canHaveDecorators ? ts.canHaveDecorators(node) && ts.getDecorators(node) : node.decorators) || []).map((d) => {
  const call = ts.isCallExpression(d.expression) ? d.expression : null
  return { name: (call ? call.expression : d.expression).getText(), args: call ? [...call.arguments] : [], text: d.getText() }
})
const words = (node) => !node ? [''] : ts.isStringLiteralLike(node) ? [node.text] : ts.isArrayLiteralExpression(node) ? node.elements.flatMap(words)
  : ts.isObjectLiteralExpression(node) ? words((node.properties.find((p) => p.name && p.name.getText() === 'path') || {}).initializer) : ['']
const line = (src, at) => src.getLineAndCharacterOfPosition(at).line + 1

// Every class, interface, enum, type and constant by its name, so that a body can be explained
const named = new Map()
let prefix = '', global_ = []
const see = (src) => (node) => {
  if ((ts.isClassDeclaration(node) || ts.isInterfaceDeclaration(node) || ts.isEnumDeclaration(node) || ts.isTypeAliasDeclaration(node)) && node.name && !named.has(node.name.text)) named.set(node.name.text, node)
  if (ts.isCallExpression(node)) {
    const what = node.expression.getText()
    if (/\.setGlobalPrefix$/.test(what)) prefix = words(node.arguments[0])[0]
    if (/\.useGlobalGuards$/.test(what)) global_.push(node.arguments.map((a) => a.getText()).join(', '))
  }
  if (ts.isObjectLiteralExpression(node) && /\bAPP_GUARD\b/.test(node.getText())) {
    const use = node.properties.find((p) => p.name && /^use/.test(p.name.getText()))
    if (use && use.initializer) global_.push(use.initializer.getText().slice(0, 80))
  }
  ts.forEachChild(node, see(src))
}
files.forEach((src) => see(src)(src))

const schema = [path.join(root, 'prisma/schema.prisma')].filter(fs.existsSync).map((f) => fs.readFileSync(f, 'utf8')).join('\n')
const enums = new Map([...schema.matchAll(/^enum (\w+) \{[^}]*\}/gm)].map((m) => [m[1], m[0]]))

// The text of a type and of what it is made of: UpdateDto extends PartialType(CreateDto)
const shape = (names, most = 5000) => {
  const out = [], seen = new Set(), todo = [...names]
  while (todo.length && out.join('\n').length < most) {
    const name = todo.shift()
    if (seen.has(name)) continue
    seen.add(name)
    const node = named.get(name)
    if (!node) { if (enums.has(name)) out.push(enums.get(name)); continue }
    if (ts.isClassDeclaration(node) && marks(node).some((m) => /^(?:Injectable|Controller|Module)$/.test(m.name))) continue
    out.push(node.getText())
    todo.push(...new Set(node.getText().match(/\b[A-Z]\w+/g) || []))
  }
  return out.join('\n\n').slice(0, most)
}

const typeOf = (node) => (node && node.type ? node.type.getText() : '')
// What this.service.method(...) of a class stands for: {"service.method": the method}
const calls = (method, home) => {
  const types = new Map()
  for (const m of home.members) {
    if (ts.isConstructorDeclaration(m)) m.parameters.forEach((p) => types.set(p.name.getText(), typeOf(p)))
    else if (ts.isPropertyDeclaration(m) && m.type) types.set(m.name.getText(), typeOf(m))
  }
  const out = []
  const look = (node) => {
    if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression)) {
      const [on, name] = [node.expression.expression.getText(), node.expression.name.text]
      const cls = on === 'this' ? home : /^this\.\w+$/.test(on) ? named.get(types.get(on.slice(5))) : null
      const found = cls && ts.isClassDeclaration(cls) && cls.members.find((m) => m.body && m.name && m.name.getText() === name)
      if (found) out.push([found, cls])
    }
    ts.forEachChild(node, look)
  }
  look(method)
  return out
}
// The code behind an endpoint: what it calls, and what that calls
const behind = (method, home, most = 9000) => {
  const out = [], seen = new Set([method]), todo = calls(method, home).map((c) => [...c, 1])
  while (todo.length && out.join('\n').length < most) {
    const [m, cls, deep] = todo.shift()
    if (seen.has(m)) continue
    seen.add(m)
    out.push(`// ${cls.name ? cls.name.text : ''}, ${path.relative(root, m.getSourceFile().fileName)}, line ${line(m.getSourceFile(), m.getStart())}\n${m.getText()}`)
    if (deep < 3) todo.push(...calls(m, cls).map((c) => [...c, deep + 1]))
  }
  return out.join('\n\n').slice(0, most)
}

const routes = []
for (const src of files) {
  const look = (node) => {
    if (!ts.isClassDeclaration(node)) return ts.forEachChild(node, look)
    const all = marks(node), control = all.find((m) => m.name === 'Controller')
    if (!control) return
    for (const m of node.members) {
      if (!ts.isMethodDeclaration(m) || !m.name) continue
      const own = marks(m)
      for (const mark of own.filter((d) => VERBS[d.name])) {
        const takes = m.parameters.flatMap((p) => marks(p).filter((d) => /^(?:Param|Query|Body|Headers|UploadedFiles?)$/.test(d.name)).map((d) => ({ in: d.name.toLowerCase(), name: words(d.args[0])[0], type: typeOf(p), pipes: d.args.slice(ts.isStringLiteralLike(d.args[0] || {}) ? 1 : 0).map((a) => a.getText()).join(', '), optional: !!p.questionToken || !!p.initializer })))
        for (const base of words(control.args[0])) for (const end of words(mark.args[0])) {
          routes.push({
            verb: VERBS[mark.name], path: '/' + [prefix, base, end].flatMap((w) => w.split('/')).filter(Boolean).join('/'), name: m.name.getText(), controller: node.name ? node.name.text : '',
            file: src.fileName, line: line(src, m.name.getStart()), from: line(src, m.getFullStart() + m.getLeadingTriviaWidth()), to: line(src, m.end), takes,
            marks: [...all.filter((d) => d.name !== 'Controller'), ...own.filter((d) => !VERBS[d.name])].map((d) => d.text.replace(/\s+/g, ' ').slice(0, 160)),
            code: m.getText(), types: shape(takes.flatMap((t) => t.type.match(/\b[A-Z]\w+/g) || [])), behind: behind(m, node),
          })
        }
      }
    }
  }
  look(src)
}
console.log(JSON.stringify({ prefix, guards: global_, routes }))
