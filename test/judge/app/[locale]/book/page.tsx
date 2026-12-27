import type { Locale } from 'next-intl'
import { getTranslations, setRequestLocale } from 'next-intl/server'
import { connection } from 'next/server'
import { button, field } from '@/components/ui'
import { freeSlots } from '@/lib/data/bookings'
import { BookForm } from './form'

export default async function Book({ params, searchParams }: { params: Promise<{ locale: string }>; searchParams: Promise<{ day?: string }> }) {
  setRequestLocale((await params).locale as Locale)
  await connection()
  const t = await getTranslations('book')
  const asked = (await searchParams).day ?? ''
  const today = new Date().toISOString().slice(0, 10)
  const day = /^\d{4}-\d{2}-\d{2}$/.test(asked) && asked >= today ? asked : ''
  return (
    <section className="mx-auto max-w-3xl px-6 py-16">
      <h1 className="font-title text-3xl font-heading">{t('title')}</h1>
      <form method="get" className="mt-8 flex items-end gap-4">
        <div><label htmlFor="day">{t('day')}</label><input id="day" name="day" type="date" min={today} defaultValue={day} required className={field} /></div>
        <button className={button}>{t('show')}</button>
      </form>
      {day && <BookForm day={day} slots={freeSlots(day)} />}
    </section>
  )
}
