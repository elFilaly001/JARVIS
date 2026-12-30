'use client'

import { Accordion } from '@base-ui/react/accordion'
import { Plus } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'

/** Fixed: lines that open: questions with answers, details of a service, filters. The search of the browser finds closed ones too.
 *  <Questions items={[{ title: t('q1'), content: t('a1') }]} />. `several` = more than one may stay open, `open` = the number of the one that is open at first. */
export function Questions({ items, several = false, open, className }: { items: { title: string; content: ReactNode }[]; several?: boolean; open?: number; className?: string }) {
  return (
    <Accordion.Root multiple={several} hiddenUntilFound defaultValue={open === undefined ? [] : [open]} className={cn('border-y border-line font-text text-ink', className)}>
      {items.map((one, at) => (
        <Accordion.Item key={one.title} value={at} className="border-b border-line last:border-0">
          <Accordion.Header>
            <Accordion.Trigger className="group flex min-h-14 w-full cursor-pointer items-center justify-between gap-6 py-3 text-start font-semibold hover:text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
              {one.title}<Plus aria-hidden className="size-5 shrink-0 text-quiet transition-transform group-data-panel-open:rotate-45" />
            </Accordion.Trigger>
          </Accordion.Header>
          <Accordion.Panel className="h-(--accordion-panel-height) overflow-hidden text-quiet transition-[height] duration-200 data-ending-style:h-0 data-starting-style:h-0"><div className="max-w-prose pb-5">{one.content}</div></Accordion.Panel>
        </Accordion.Item>
      ))}
    </Accordion.Root>
  )
}
