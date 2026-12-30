'use client'

import { Popover } from '@base-ui/react/popover'
import { CircleHelp } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'

/** Fixed: a question mark with a short explanation, with the mouse, a finger or the keyboard. Only for what most people know: what everybody must read stands on the page.
 *  <Hint label={t('whatIsThis')}>{t('explained')}</Hint> */
export function Hint({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  return (
    <Popover.Root>
      <Popover.Trigger openOnHover aria-label={label} className={cn('inline-grid size-11 cursor-pointer place-items-center rounded-full align-middle text-quiet hover:text-accent focus-visible:outline-2 focus-visible:outline-accent', className)}><CircleHelp aria-hidden className="size-5" /></Popover.Trigger>
      <Popover.Portal data-over>
        <Popover.Positioner sideOffset={2} collisionPadding={16} className="z-[70]"><Popover.Popup className="max-w-72 rounded-box bg-dark px-4 py-3 font-text text-sm text-on-dark outline-none">{children}</Popover.Popup></Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  )
}
