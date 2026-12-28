'use client'

import { useLocale, useTranslations } from 'next-intl'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { cn } from '@/lib/cn'

/** One thing on the chart: its name, and a number for every row. */
export type Point = { name: string } & Record<string, string | number>
const SHADES = ['var(--color-accent)', 'var(--color-ink)', 'color-mix(in srgb, var(--color-accent) 45%, var(--color-surface))', 'var(--color-quiet)', 'color-mix(in srgb, var(--color-ink) 30%, var(--color-surface))']

/** Fixed: a chart in the colours and letters of the site. `kind`: bar (compare), line or area (over time), donut (parts of a whole, at most five).
 *  <Chart kind="bar" label={t('perMonth')} data={[{ name: 'Jan', orders: 12 }]} rows={[{ key: 'orders', label: t('orders') }]} unit="€" />. A name like 2027-01 or 2027-01-14 is shown as a date. `label` is read out to who can't see it: the page writes its own heading. */
export function Chart({ kind, label, data, rows, unit = '', className }: { kind: 'bar' | 'line' | 'area' | 'donut'; label: string; data: Point[]; rows: { key: string; label: string }[]; unit?: string; className?: string }) {
  const t = useTranslations('parts')
  const locale = useLocale()
  const say = (value: unknown) => new Intl.NumberFormat(locale).format(Number(value)) + (unit && ` ${unit}`)
  const named = (name: unknown) => {
    const [, year, month, day] = /^(\d{4})-(\d\d)(?:-(\d\d))?$/.exec(String(name)) ?? []
    return year ? new Intl.DateTimeFormat(locale, { month: 'short', timeZone: 'UTC', ...(day ? { day: 'numeric' } : { year: 'numeric' }) }).format(Date.UTC(Number(year), Number(month) - 1, Number(day ?? 1))) : String(name)
  }
  const first = rows[0]
  if (!data.length || !first) return <p className={cn('border-y border-line py-10 text-quiet', className)}>{t('nothing')}</p>

  const parts = [
    <CartesianGrid key="grid" vertical={false} stroke="var(--color-line)" />,
    <XAxis key="x" dataKey="name" tickFormatter={named} tickLine={false} axisLine={{ stroke: 'var(--color-line)' }} tick={{ fill: 'var(--color-quiet)', fontSize: 13 }} reversed={locale === 'ar'} />,
    <YAxis key="y" width={56} allowDecimals={rows.some((row) => data.some((one) => Number(one[row.key]) % 1 !== 0))} tickLine={false} axisLine={false} tick={{ fill: 'var(--color-quiet)', fontSize: 13 }} orientation={locale === 'ar' ? 'right' : 'left'} tickFormatter={(value) => new Intl.NumberFormat(locale, { notation: 'compact' }).format(Number(value))} />,
    <Tooltip key="tip" formatter={say} labelFormatter={named} cursor={{ fill: 'var(--color-line)', opacity: 0.4 }} contentStyle={{ background: 'var(--color-surface)', color: 'var(--color-ink)', border: '1px solid var(--color-line)', borderRadius: 'var(--radius-box)', boxShadow: 'none' }} />,
    rows.length > 1 && <Legend key="legend" iconType="square" formatter={(name) => <span className="text-sm text-ink">{name}</span>} />,
  ]
  const same = { data, margin: { top: 8, right: 0, bottom: 0, left: 0 }, accessibilityLayer: true }
  return (
    <figure className={cn('font-text', className)}>
      <div role="img" aria-label={label} className="h-72 w-full md:h-80">
        <ResponsiveContainer width="100%" height="100%">
          {kind === 'donut' ? (
            <PieChart accessibilityLayer>
              <Pie data={data} dataKey={first.key} nameKey="name" innerRadius="58%" outerRadius="92%" stroke="var(--color-paper)" strokeWidth={3} isAnimationActive={false}>
                {data.map((one, at) => <Cell key={one.name} fill={SHADES[at % SHADES.length]} />)}
              </Pie>
              <Tooltip formatter={say} contentStyle={{ background: 'var(--color-surface)', color: 'var(--color-ink)', border: '1px solid var(--color-line)', borderRadius: 'var(--radius-box)', boxShadow: 'none' }} />
              <Legend itemSorter={null} iconType="square" formatter={(name) => <span className="text-sm text-ink">{name}</span>} />
            </PieChart>
          ) : kind === 'line' ? (
            <LineChart {...same}>{parts}{rows.map((row, at) => <Line key={row.key} dataKey={row.key} name={row.label} stroke={SHADES[at % SHADES.length]} strokeWidth={2.5} dot={false} isAnimationActive={false} />)}</LineChart>
          ) : kind === 'area' ? (
            <AreaChart {...same}>{parts}{rows.map((row, at) => <Area key={row.key} dataKey={row.key} name={row.label} stroke={SHADES[at % SHADES.length]} strokeWidth={2.5} fill={SHADES[at % SHADES.length]} fillOpacity={0.14} isAnimationActive={false} />)}</AreaChart>
          ) : (
            <BarChart {...same}>{parts}{rows.map((row, at) => <Bar key={row.key} dataKey={row.key} name={row.label} fill={SHADES[at % SHADES.length]} maxBarSize={56} isAnimationActive={false} />)}</BarChart>
          )}
        </ResponsiveContainer>
      </div>
      <table className="sr-only">
        <caption>{label}</caption>
        <tbody>{data.map((one) => <tr key={one.name}><th scope="row">{named(one.name)}</th>{rows.map((row) => <td key={row.key}>{say(one[row.key])}</td>)}</tr>)}</tbody>
      </table>
    </figure>
  )
}
