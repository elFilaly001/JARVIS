'use server'
import type { Sent } from '@/components/site/form'

const taken = (form: FormData): Sent | null => (form.get('name') === 'Taken' ? { errors: { name: 'That name is taken' } } : null)
export async function keep(_: Sent, form: FormData): Promise<Sent> {
  return taken(form) ?? { done: `Kept ${form.get('name')} ${form.get('kind')} ${form.get('id') ?? 'new'}` }
}
export async function remove(_: Sent, form: FormData): Promise<Sent> {
  return { done: `Removed ${form.get('id')}` }
}
export async function book(_: Sent, form: FormData): Promise<Sent> {
  return taken(form) ?? { done: `Booked ${form.get('name')}${form.has('kind') ? ` ${form.get('kind')} ${form.getAll('extras')} ${form.getAll('news').length}` : ''}` }
}
