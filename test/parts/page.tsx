// Every ready part of workshop/start/parts on one page: build_test.py opens it in the browser.
import type { Locale } from 'next-intl'
import { setRequestLocale } from 'next-intl/server'
import { Calendar } from '@/components/site/calendar'
import { Chart } from '@/components/site/chart'
import { ManageList } from '@/components/site/manage-list'
import { Numbers } from '@/components/site/numbers'
import { Workspace } from '@/components/site/workspace'
import { keep, remove } from './actions'
import { DataTable } from '@/components/site/data-table'
import { Gallery } from '@/components/site/gallery'
export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale as Locale)
  const d = ['2027-01','2027-02','2027-03','2027-04','2027-05'].map((name, i) => ({ name, a: 12 + i * 7 % 30, b: 5 + i * 11 % 20 }))
  const rows = Array.from({ length: 23 }, (_, i) => ({ id: i, name: 'Row ' + i, day: '2027-01-' + String(i + 1).padStart(2, '0'), price: i * 1250 }))
  const now = new Date().toISOString().slice(0, 8)
  return <div className="mx-auto grid max-w-6xl gap-16 p-6"><h1>{d.length}</h1>
    <div className="grid min-w-0 gap-10 md:grid-cols-2">{(['bar','line','area','donut'] as const).map((k) => <Chart key={k} kind={k} label={k} data={d} rows={k === 'donut' ? [{ key: 'a', label: 'A' }] : [{ key: 'a', label: 'A' }, { key: 'b', label: 'B' }]} />)}</div>
    <DataTable label="t" rows={rows} columns={[{ key: 'name', label: 'Name' }, { key: 'day', label: 'Day', kind: 'day' }, { key: 'price', label: 'Price', kind: 'money' }]} />
    <Calendar label="c" dayLink="/?day=" entries={[{ id: 1, title: 'Anna', day: now + '10', time: '10:00' }, { id: 2, title: 'All day', day: now + '15' }]} />
    <Workspace label="Desk" links={[{ href: '/', label: 'First' }, { href: '/other', label: 'Other' }]}>
      <Numbers label="n" lead figures={[{ label: 'Waiting', value: 12 }, { label: 'Each', value: 6.5, kind: 'minutes' }, { label: 'Paid', value: 125000, kind: 'money', change: -4 }]} />
      <ManageList label="People" items={Array.from({ length: 7 }, (_, i) => ({ id: i + 1, title: 'Person ' + (i + 1), facts: ['p' + (i + 1) + '@example.com'], state: { label: i ? 'On' : 'Off', good: i > 0 }, values: { name: 'Person ' + (i + 1), kind: 'b' } }))}
        fields={[{ name: 'name', label: 'Name', required: true }, { name: 'kind', label: 'Kind', kind: 'choice', options: [{ value: 'a', label: 'Aa' }, { value: 'b', label: 'Bb' }] }, { name: 'note', label: 'Note', kind: 'long' }]}
        add={{ send: keep, open: 'Add person' }} change={{ send: keep, open: 'Change' }} remove={{ send: remove, open: 'Remove', text: 'Gone for good.' }} />
    </Workspace>
    <Gallery label="g">{[1,2,3,4].map((n) => <div key={n} className="h-40 bg-dark p-6 text-on-dark">{n}</div>)}</Gallery></div>
}
