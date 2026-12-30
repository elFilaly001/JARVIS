'use client'

import { DirectionProvider } from '@base-ui/react/direction-provider'
import { Tabs as Base } from '@base-ui/react/tabs'
import { useLocale } from 'next-intl'
import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'

/** Fixed: two to six views of the same thing in one place, one visible at a time. For different things make pages.
 *  <Tabs label={t('orders')} tabs={[{ value: 'open', label: t('open'), content: <OpenOrders /> }, { value: 'done', label: t('done'), content: <DoneOrders /> }]} /> */
export function Tabs({ label, tabs, start, className }: { label: string; tabs: { value: string; label: string; content: ReactNode }[]; start?: string; className?: string }) {
  return (
    <DirectionProvider direction={useLocale() === 'ar' ? 'rtl' : 'ltr'}>
      <Base.Root defaultValue={start ?? tabs[0]?.value} className={cn('font-text text-ink', className)}>
        <Base.List aria-label={label} className="flex overflow-x-auto border-b border-line">
          {tabs.map((one) => <Base.Tab key={one.value} value={one.value} className="min-h-11 cursor-pointer border-b-2 border-transparent px-4 whitespace-nowrap text-quiet hover:text-ink focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent data-active:border-accent data-active:font-semibold data-active:text-ink">{one.label}</Base.Tab>)}
        </Base.List>
        {tabs.map((one) => <Base.Panel key={one.value} value={one.value} keepMounted className="py-6 focus-visible:outline-2 focus-visible:outline-accent">{one.content}</Base.Panel>)}
      </Base.Root>
    </DirectionProvider>
  )
}
