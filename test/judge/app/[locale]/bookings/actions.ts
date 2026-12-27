'use server'

import { revalidatePath } from 'next/cache'
import { requireAdmin } from '@/lib/accounts'
import { cancelBooking } from '@/lib/data/bookings'

export async function cancel(form: FormData): Promise<void> {
  await requireAdmin()
  cancelBooking(Number(form.get('id')))
  revalidatePath('/', 'layout')
}
