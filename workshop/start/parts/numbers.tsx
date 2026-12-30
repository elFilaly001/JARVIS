import { useFormatter } from 'next-intl'
import { cn } from '@/lib/cn'

/** `kind`: money is in whole cents, percent is 0 to 100, minutes gets its unit. `change` = against the time before, in percent. */
export type Figure = { label: string; value: number | null; kind?: 'number' | 'money' | 'percent' | 'minutes'; change?: number; hint?: string }

/** Fixed: the figures that count, side by side with lines between them, no boxes. The first one is the most important, `lead` makes it large.
 *  <Numbers label={t('today')} figures={[{ label: t('waiting'), value: 12 }, { label: t('perTicket'), value: 6, kind: 'minutes' }]} lead /> */
export function Numbers({ label, figures, lead = false, currency = 'EUR', className }: { label: string; figures: Figure[]; lead?: boolean; currency?: string; className?: string }) {
  const format = useFormatter()
  const show = ({ value, kind }: Figure) => value === null ? '–'
    : kind === 'money' ? format.number(value / 100, { style: 'currency', currency })
    : kind === 'percent' ? format.number(value / 100, { style: 'percent' })
    : kind === 'minutes' ? format.number(value, { style: 'unit', unit: 'minute', maximumFractionDigits: 1 })
    : format.number(value)
  return (
    <dl aria-label={label} className={cn('flex flex-wrap border-y border-line font-text text-ink', className)}>
      {figures.map((one, at) => (
        <div key={one.label} className={cn('flex basis-full flex-col-reverse justify-end gap-1 border-line py-5 not-last:border-b sm:flex-1 sm:basis-40 sm:pe-6 sm:not-first:ps-6 sm:not-last:border-e sm:not-last:border-b-0', lead && at === 0 && 'sm:flex-2')}>
          {one.hint && <dd className="text-sm text-quiet">{one.hint}</dd>}
          {one.change !== undefined && <dd className={cn('text-sm', one.change < 0 ? 'text-bad' : 'text-good')}>{format.number(one.change / 100, { style: 'percent', signDisplay: 'exceptZero' })}</dd>}
          <dd className={cn('font-title font-heading tabular-nums', lead && at === 0 ? 'text-6xl' : 'text-3xl')}>{show(one)}</dd>
          <dt className="text-sm text-quiet">{one.label}</dt>
        </div>
      ))}
    </dl>
  )
}
