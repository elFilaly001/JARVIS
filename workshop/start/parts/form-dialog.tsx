import type { ReactNode } from 'react'
import { SendForm, type Field, type Part, type Send } from '@/components/site/form'
import { Modal } from '@/components/site/modal'

/** Fixed: a button that opens a form in a window: add, change, or "are you sure?" with no fields and `danger`. It closes when the action gives back `done`, and a short message says that text.
 *  <FormDialog open={t('add')} title={t('addTitle')} fields={[{ name: 'name', label: t('name'), required: true }]} send={addMember} label={t('save')} />. `hidden={{ id: row.id }}` for the row it is about, `place="side"` for a long form. */
export function FormDialog({ open, title, text, fields = [], hidden, send, label, steps, danger = false, quiet = false, place, className }: {
  open: ReactNode; title: string; text?: string; fields?: Field[]; hidden?: Record<string, string | number>; send: Send; label: string; steps?: Part[]; danger?: boolean; quiet?: boolean; place?: 'centre' | 'side' | 'bottom'; className?: string
}) {
  return <Modal open={open} title={title} text={text} place={place} look={quiet ? 'quiet' : 'main'} className={className}><SendForm fields={fields} hidden={hidden} send={send} label={label} steps={steps} danger={danger} /></Modal>
}
