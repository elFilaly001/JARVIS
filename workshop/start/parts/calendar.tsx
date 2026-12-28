'use client'

import FullCalendar from '@fullcalendar/react'
import dayGrid from '@fullcalendar/react/daygrid'
import interaction from '@fullcalendar/react/interaction'
import list from '@fullcalendar/react/list'
import arabic from '@fullcalendar/react/locales/ar'
import french from '@fullcalendar/react/locales/fr'
import { useLocale, useTranslations } from 'next-intl'
import { useSyncExternalStore } from 'react'
import { useRouter } from '@/i18n/navigation'
import { cn } from '@/lib/cn'
import '@fullcalendar/react/skeleton.css'

/** `day` is YYYY-MM-DD, `time` HH:MM. */
export type Entry = { id: string | number; title: string; day: string; time?: string }

const watch = (tell: () => void) => {
  const wide = matchMedia('(min-width: 48rem)')
  wide.addEventListener('change', tell)
  return () => wide.removeEventListener('change', tell)
}

/** Fixed: a month with what happens on each day, in the colours and letters of the site; on a phone a list of the month.
 *  <Calendar label={t('bookings')} entries={[{ id: 1, title: 'Anna', day: '2027-01-14', time: '10:00' }]} dayLink="/book?day=" />. With `dayLink` a click on a day goes to that page with the day behind it. */
export function Calendar({ label, entries, dayLink, className }: { label: string; entries: Entry[]; dayLink?: string; className?: string }) {
  const t = useTranslations('parts')
  const locale = useLocale()
  const router = useRouter()
  const wide = useSyncExternalStore(watch, () => matchMedia('(min-width: 48rem)').matches, () => true)
  return (
    <section aria-label={label} className={cn('font-text text-ink', className)}>
      <FullCalendar key={String(wide)} plugins={[dayGrid, list, interaction]} locales={[french, arabic]} locale={locale} direction={locale === 'ar' ? 'rtl' : 'ltr'} initialView={wide ? 'dayGridMonth' : 'listMonth'} height="auto" firstDay={1} fixedWeekCount={false} dayMaxEvents={3} eventDisplay="block"
        events={entries.map((one) => ({ id: String(one.id), title: one.title, start: one.time ? `${one.day}T${one.time}` : one.day, allDay: !one.time }))}
        dateClick={dayLink ? (at) => router.push(`${dayLink}${at.dateStr.slice(0, 10)}`) : undefined}
        headerToolbar={{ start: 'title', end: 'today prev,next' }} buttons={{ today: { text: t('today') }, prev: { text: t('back') }, next: { text: t('next') } }} noEventsContent={t('nothing')}
        toolbarClass="mb-4 flex flex-wrap items-center justify-between gap-3" toolbarSectionClass="flex flex-wrap items-center gap-2" toolbarTitleClass="font-title font-heading text-2xl" buttonGroupClass="flex gap-2"
        buttonClass="min-h-11 rounded-button border border-line px-4 text-sm text-ink hover:border-accent disabled:text-quiet focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        tableClass="border border-line" dayHeaderClass="border border-line bg-surface" dayHeaderInnerClass="px-2 py-2 text-sm font-semibold" dayHeaderDividerClass="border-b border-ink" dayRowClass="border border-line"
        dayCellClass={(day) => cn('min-h-24 border border-line', day.isOther && 'text-quiet', dayLink && 'cursor-pointer hover:bg-surface')} dayCellTopInnerClass={(day) => cn('m-1 grid size-7 place-items-center text-sm', day.isToday && 'bg-accent text-on-accent rounded-button')}
        rowEventClass="mx-1 mb-1 rounded-box bg-accent text-on-accent" rowEventInnerClass="flex gap-1 overflow-clip px-2 py-1 text-xs" rowMoreLinkInnerClass="px-2 text-xs text-accent underline"
        listDayClass="border-b border-line py-3" listDayHeaderClass="bg-paper" listDayHeaderInnerClass="text-sm font-semibold" listItemEventInnerClass="flex gap-3 py-1 text-sm" popoverClass="z-50 border border-line bg-surface p-2" />
    </section>
  )
}
