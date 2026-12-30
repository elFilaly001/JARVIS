'use client'

import { Progress as Base } from '@base-ui/react/progress'
import { cn } from '@/lib/cn'

/** Fixed: how far something is, with its number: places taken, steps done, a goal. `value` of `most`.
 *  <Progress label={t('places')} value={12} most={40} /> */
export function Progress({ label, value, most = 100, className }: { label: string; value: number; most?: number; className?: string }) {
  return (
    <Base.Root value={value} max={most} className={cn('grid grid-cols-[1fr_auto] gap-2 font-text text-sm text-ink', className)}>
      <Base.Label>{label}</Base.Label>
      <span dir="ltr" className="tabular-nums text-quiet">{value} / {most}</span>
      <Base.Track className="col-span-2 h-2 overflow-hidden rounded-box bg-line"><Base.Indicator className="bg-accent transition-[width]" /></Base.Track>
    </Base.Root>
  )
}
