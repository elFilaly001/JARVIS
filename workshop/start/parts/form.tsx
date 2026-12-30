'use client'

import { Field as Base } from '@base-ui/react/field'
import { Form } from '@base-ui/react/form'
import { Switch } from '@base-ui/react/switch'
import { Eye, EyeOff } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { useActionState, useEffect, useRef, useState } from 'react'
import { Choice, type Option } from '@/components/site/choice'
import { Finder } from '@/components/site/finder'
import { useClose } from '@/components/site/modal'
import { useSay } from '@/components/site/toast'
import { cn } from '@/lib/cn'

/** One field. `kind`: long = several lines, moment = day and time, choice = a list that opens (over ten options it can be searched), one = the options are all visible, several = tick more than one (form.getAll(name)), yes = a box to tick, switch = on or off, range = a slider, file. `half` = two beside each other on a wide screen. */
export type Field = { name: string; label: string; kind?: 'text' | 'long' | 'email' | 'tel' | 'url' | 'password' | 'number' | 'day' | 'time' | 'moment' | 'choice' | 'one' | 'several' | 'yes' | 'switch' | 'range' | 'file'; value?: string | number | boolean | string[] | null; options?: Option[]; required?: boolean; min?: string | number; max?: string | number; step?: number; accept?: string; hint?: string; half?: boolean }
/** What the action gives back, all of it translated already with getTranslations: `done` = what the visitor reads when it worked, `errors` = by the name of the field, `error` = about all of it. What was typed stays by itself. */
export type Sent = { done?: string; error?: string; errors?: Record<string, string> }
export type Send = (before: Sent, form: FormData) => Promise<Sent>
export type Part = { title: string; fields: string[] }

const line = 'min-h-11 w-full rounded-box border border-line bg-surface px-3 text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent aria-invalid:border-bad'
const kinds: Partial<Record<NonNullable<Field['kind']>, string>> = { email: 'email', tel: 'tel', url: 'url', password: 'password', number: 'number', day: 'date', time: 'time', moment: 'datetime-local', range: 'range', file: 'file' }
const fills: Record<string, string> = { email: 'email', tel: 'tel', name: 'name', password: 'current-password' }

function One({ one, error, typed }: { one: Field; error?: string; typed?: string[] }) {
  const t = useTranslations('parts')
  const [open, setOpen] = useState(false)
  const kind = one.kind ?? 'text'
  const all = typed ?? (Array.isArray(one.value) ? one.value : one.value === true ? ['on'] : one.value === false || one.value == null ? [] : [String(one.value)])
  const value = all[0] ?? ''
  const box = one.half ? 'sm:col-span-1' : 'sm:col-span-2'
  if (kind === 'choice') return (one.options?.length ?? 0) > 10 ? <Finder className={box} name={one.name} label={one.label} options={one.options ?? []} defaultValue={value} required={one.required} error={error} />
    : <Choice className={box} name={one.name} label={one.label} options={one.options ?? []} defaultValue={value} error={error} />
  const more = (
    <>
      {one.hint && <Base.Description className="mt-2 text-sm text-quiet">{one.hint}</Base.Description>}
      {error ? <Base.Error match role="alert" className="mt-2 text-sm text-bad">{error}</Base.Error> : (
        <>
          <Base.Error match="valueMissing" role="alert" className="mt-2 text-sm text-bad">{t('missing')}</Base.Error>
          {(['typeMismatch', 'patternMismatch', 'badInput', 'rangeUnderflow', 'rangeOverflow', 'stepMismatch'] as const).map((why) => <Base.Error key={why} match={why} role="alert" className="mt-2 text-sm text-bad">{t('wrong')}</Base.Error>)}
        </>
      )}
    </>
  )
  if (kind === 'one' || kind === 'several') return (
    <fieldset className={box} aria-invalid={error ? true : undefined}>
      <legend className="mb-2 text-sm font-semibold">{one.label}</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {one.options?.map((option) => (
          <label key={option.value} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-box border border-line bg-surface px-3 has-checked:border-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent">
            <input type={kind === 'one' ? 'radio' : 'checkbox'} name={one.name} value={option.value} defaultChecked={all.includes(option.value)} required={kind === 'one' && one.required} className="size-5 accent-accent" />{option.label}
          </label>
        ))}
      </div>
      {error ? <p role="alert" className="mt-2 text-sm text-bad">{error}</p> : one.hint && <p className="mt-2 text-sm text-quiet">{one.hint}</p>}
    </fieldset>
  )
  if (kind === 'yes' || kind === 'switch') return (
    <Base.Root name={one.name} className={box}>
      <Base.Label className="flex min-h-11 cursor-pointer items-center gap-3">
        {kind === 'yes' ? <Base.Control render={<input type="checkbox" value="on" defaultChecked={value === 'on' || value === 'true'} />} required={one.required} className="size-5 shrink-0 accent-accent" /> : (
          <Switch.Root defaultChecked={value === 'on' || value === 'true'} className="flex h-7 w-12 shrink-0 items-center rounded-full border border-line bg-paper p-0.5 transition-colors data-checked:border-accent data-checked:bg-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
            <Switch.Thumb className="size-5 rounded-full bg-quiet transition-transform data-checked:translate-x-5 data-checked:bg-on-accent rtl:data-checked:-translate-x-5" />
          </Switch.Root>
        )}
        {one.label}
      </Base.Label>
      {more}
    </Base.Root>
  )
  return (
    <Base.Root name={one.name} className={box}>
      <Base.Label className="mb-2 block text-sm font-semibold">{one.label}</Base.Label>
      <div className="relative">
        {kind === 'long' ? <Base.Control render={<textarea rows={4} />} aria-invalid={error ? true : undefined} required={one.required} maxLength={Number(one.max ?? 1000)} defaultValue={value} className={cn(line, 'py-2')} />
          : <Base.Control type={open ? 'text' : kinds[kind] ?? 'text'} aria-invalid={error ? true : undefined /* not `invalid` on the field: the library would never send the form again */} required={one.required} defaultValue={kind === 'file' ? undefined : value} autoComplete={fills[kind] ?? fills[one.name]} accept={one.accept} step={one.step}
              {...(kinds[kind] && !['email', 'tel', 'url', 'password'].includes(kind) ? { min: one.min, max: one.max } : { maxLength: Number(one.max ?? 200) })}
              className={cn(line, kind === 'range' && 'border-0 bg-transparent px-0 accent-accent', kind === 'password' && 'pe-12', kind === 'file' && 'py-2 file:me-4 file:border-0 file:bg-transparent file:font-semibold file:text-accent')} />}
        {kind === 'password' && <button type="button" aria-label={t(open ? 'hide' : 'show')} onClick={() => setOpen(!open)} className="absolute inset-y-0 end-0 grid w-11 place-items-center text-quiet hover:text-ink focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent">{open ? <EyeOff aria-hidden className="size-5" /> : <Eye aria-hidden className="size-5" />}</button>}
      </div>
      {more}
    </Base.Root>
  )
}

/** Fixed: every form that is sent: labels, checks, errors at their field, nothing typed is lost, and what happened is said. On a page the answer stands above the button; in a <Modal> the window closes and a short message says it.
 *  <SendForm fields={[{ name: 'name', label: t('name'), required: true }, { name: 'day', label: t('day'), kind: 'day', half: true }]} send={book} label={t('send')} />. `hidden={{ id: row.id }}` for the row it is about.
 *  Long ones in steps: `steps={[{ title: t('who'), fields: ['name', 'phone'] }, { title: t('when'), fields: ['day'] }]}`. The action has the type Send and stands in actions.ts. */
export function SendForm({ fields, send, label, hidden, steps, danger = false, className }: { fields: Field[]; send: Send; label: string; hidden?: Record<string, string | number>; steps?: Part[]; danger?: boolean; className?: string }) {
  const t = useTranslations('parts')
  const say = useSay()
  const close = useClose()
  const form = useRef<HTMLFormElement>(null)
  const check = useRef<Form.Actions>(null)
  const [at, setAt] = useState(0)
  const [state, act, busy] = useActionState(async (_: { got: Sent; typed: Record<string, string[]>; time: number }, sent: FormData) => {
    const got = await send({}, sent)
    const typed: Record<string, string[]> = {}
    for (const one of fields) if (one.kind !== 'password' && one.kind !== 'file') typed[one.name] = sent.getAll(one.name).filter((v) => typeof v === 'string')
    return { got, typed: got.done ? {} : typed, time: Date.now() }
  }, { got: {}, typed: {}, time: 0 })
  const { got, typed, time } = state
  const told = useRef(0)
  useEffect(() => {
    if (told.current === time) return
    told.current = time
    if (got.done) {
      setAt(0)
      if (close) {
        say(got.done)
        close()
      }
    } else if (steps) { // back to the step where something is wrong
      const wrong = steps.findIndex((s) => s.fields.some((name) => got.errors?.[name]))
      if (wrong >= 0) setAt(wrong)
    }
  }, [time, got, close, say, steps])
  const last = !steps || at === steps.length - 1
  const button = 'min-h-11 cursor-pointer rounded-button px-5 font-semibold disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent'
  const next = () => {
    const wrong = [...(form.current?.querySelectorAll<HTMLInputElement>(`[data-step="${at}"] :is(input, textarea)`) ?? [])].find((e) => !e.checkValidity())
    for (const name of steps?.[at].fields ?? []) check.current?.validate(name) // each says what is missing
    if (wrong) wrong.focus()
    else setAt(at + 1)
  }
  const draw = (some: Field[]) => <div className="grid gap-5 sm:grid-cols-2">{some.map((one) => <One key={`${one.name} ${time}`} one={one} error={got.errors?.[one.name]} typed={typed[one.name]} />)}</div>
  return (
    <Form ref={form} actionsRef={check} action={act} validationMode="onBlur" className={cn('grid gap-6 font-text text-ink', className)}
      onKeyDown={(event) => {
        if (last || event.key !== 'Enter' || !(event.target instanceof HTMLInputElement)) return
        event.preventDefault()
        next()
      }}>
      {Object.entries(hidden ?? {}).map(([name, value]) => <input key={name} type="hidden" name={name} value={value} />)}
      {steps ? (
        <>
          <ol className="flex flex-wrap gap-x-6 gap-y-2 border-b border-line text-sm">
            {steps.map((one, i) => <li key={one.title} aria-current={i === at ? 'step' : undefined} className={cn('-mb-px border-b-2 border-transparent py-3 text-quiet', i === at && 'border-accent font-semibold text-ink')}>{i + 1}. {one.title}</li>)}
          </ol>
          {steps.map((one, i) => <div key={one.title} data-step={i} hidden={i !== at}>{draw(fields.filter((f) => one.fields.includes(f.name)))}</div>)}
        </>
      ) : draw(fields)}
      {got.error && <p role="alert" className="text-bad">{got.error}</p>}
      {got.done && !close && <p role="status" className="border-s-2 border-good ps-3 font-semibold text-good">{got.done}</p>}
      <div className="flex flex-wrap gap-3">
        {steps && at > 0 && <button type="button" onClick={() => setAt(at - 1)} className={cn(button, 'border border-line font-normal')}>{t('back')}</button>}
        {!last && <button type="button" data-next onClick={next} className={cn(button, 'bg-accent text-on-accent')}>{t('next')}</button>}
        <button hidden={!last} disabled={busy} className={cn(button, danger ? 'bg-bad text-surface' : 'bg-accent text-on-accent')}>{label}</button>
      </div>
    </Form>
  )
}
