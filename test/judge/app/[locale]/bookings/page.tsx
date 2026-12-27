import type { Locale } from 'next-intl'
import { getTranslations, setRequestLocale } from 'next-intl/server'
import { bookings } from '@/lib/data/bookings'
import { requireAdmin } from '@/lib/accounts'
import { cancel } from './actions'

export default async function Bookings({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale as Locale)
  await requireAdmin()
  const t = await getTranslations('bookings')
  return (
    <section className="mx-auto max-w-4xl px-6 py-16">
      <h1 className="font-title text-3xl font-heading">{t('title')}</h1>
      <ul className="mt-8 divide-y divide-line">{bookings().map((b) => (
        <li key={b.id} className="flex flex-wrap items-center justify-between gap-4 py-4">
          <span>{b.day} {b.slot} {b.name} {b.phone}</span>
          <form action={cancel}><input type="hidden" name="id" value={b.id} /><button className="min-h-11">{t('cancel')}</button></form>
        </li>
      ))}</ul>
    </section>
  )
}
