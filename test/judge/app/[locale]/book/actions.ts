'use server'

import { revalidatePath } from 'next/cache'
import { addBooking, slots } from '@/lib/data/bookings'

export type BookState = { name: string; phone: string; said?: 'done' | 'taken' | 'wrong' }

export async function book(_: BookState, form: FormData): Promise<BookState> {
  const value = (key: string) => String(form.get(key) ?? '').trim()
  const [day, slot, name, phone] = [value('day'), value('slot'), value('name').slice(0, 100), value('phone').slice(0, 40)]
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !slots.includes(slot) || !name || !phone) return { name, phone, said: 'wrong' }
  if (!addBooking({ day, slot, name, phone })) return { name, phone, said: 'taken' }
  revalidatePath('/', 'layout')
  return { name: '', phone: '', said: 'done' }
}
