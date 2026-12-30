'use client'

import { useTranslations } from 'next-intl'
import { useId, useState, type ReactNode } from 'react'
import type { Field, Send } from '@/components/site/form'
import { FormDialog } from '@/components/site/form-dialog'
import { cn } from '@/lib/cn'

export type Item = { id: number; title: string; facts?: string[]; state?: { label: string; good: boolean }; values?: Record<string, Field['value']> }

/** Fixed: things somebody looks after: search, add, change and remove, each in a window of its own. A list with lines on every width, no boxes.
 *  <ManageList label={t('members')} items={members.map((m) => ({ id: m.id, title: m.name, facts: [m.email], values: { name: m.name, email: m.email } }))} fields={[{ name: 'name', label: t('name'), required: true }, ...]}
 *    add={{ send: addMember, open: t('add') }} change={{ send: changeMember, open: t('change') }} remove={{ send: removeMember, open: t('remove'), text: t('removeText') }} />
 *  Leave out `add`, `change` or `remove` when nobody may. The actions get the fields and a hidden `id`; they check who is logged in themselves. `more` = other buttons of a row, by its id. */
export function ManageList({ label, items, fields, add, change, remove, more, className }: {
  label: string; items: Item[]; fields: Field[]; add?: { send: Send; open: string }; change?: { send: Send; open: string }; remove?: { send: Send; open: string; text: string }; more?: Record<number, ReactNode>; className?: string
}) {
  const t = useTranslations('parts')
  const id = useId()
  const [search, setSearch] = useState('')
  const shown = items.filter((one) => [one.title, ...(one.facts ?? [])].join(' ').toLowerCase().includes(search.trim().toLowerCase()))
  return (
    <section aria-label={label} className={cn('font-text text-ink', className)}>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        {items.length > 5 ? (
          <div>
            <label htmlFor={id} className="mb-2 block text-sm font-semibold">{t('search')}</label>
            <input id={id} type="search" value={search} onChange={(event) => setSearch(event.target.value)} className="h-11 w-64 max-w-full rounded-box border border-line bg-surface px-3 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent" />
          </div>
        ) : <p className="text-sm text-quiet">{t('found', { count: shown.length })}</p>}
        {add && <FormDialog open={add.open} title={add.open} fields={fields} send={add.send} label={t('save')} />}
      </div>
      <ul className="border-y border-line">
        {shown.map((one) => (
          <li key={one.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 border-b border-line py-4 last:border-0">
            <div className="min-w-0 flex-1 basis-56">
              <p className="font-semibold wrap-anywhere">{one.title}</p>
              {one.facts?.map((fact, at) => <p key={at} className="text-sm wrap-anywhere text-quiet">{fact}</p>)}
            </div>
            {one.state && <p className={cn('text-sm font-semibold', one.state.good ? 'text-good' : 'text-quiet')}>{one.state.label}</p>}
            <div className="flex flex-wrap gap-2">
              {more?.[one.id]}
              {change && <FormDialog quiet open={change.open} title={`${change.open}: ${one.title}`} fields={fields.map((f) => ({ ...f, value: one.values?.[f.name] ?? f.value }))} hidden={{ id: one.id }} send={change.send} label={t('save')} />}
              {remove && <FormDialog quiet danger open={remove.open} title={`${remove.open}: ${one.title}`} text={remove.text} hidden={{ id: one.id }} send={remove.send} label={remove.open} />}
            </div>
          </li>
        ))}
        {!shown.length && <li className="py-10 text-quiet">{t('nothing')}</li>}
      </ul>
    </section>
  )
}
