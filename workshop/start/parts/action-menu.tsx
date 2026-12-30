'use client'

import { DirectionProvider } from '@base-ui/react/direction-provider'
import { Menu } from '@base-ui/react/menu'
import { Ellipsis } from 'lucide-react'
import { useLocale } from 'next-intl'
import type { ReactNode } from 'react'
import { Link } from '@/i18n/navigation'
import { cn } from '@/lib/cn'

export type Act = { label: string; href?: string; onChoose?: () => void; icon?: ReactNode; danger?: boolean }

/** Fixed: a small menu of things to do, behind three dots or behind `open`: for a row with more than two actions, or for the account of who is logged in.
 *  <ActionMenu label={t('more')} items={[{ label: t('print'), onChoose: print }, { label: t('open'), href: `/orders/${id}` }]} /> */
export function ActionMenu({ label, items, open, className }: { label: string; items: Act[]; open?: ReactNode; className?: string }) {
  const one = 'flex min-h-11 cursor-pointer items-center gap-3 px-4 outline-none data-highlighted:bg-paper [&_svg]:size-4'
  return (
    <DirectionProvider direction={useLocale() === 'ar' ? 'rtl' : 'ltr'}>
      <Menu.Root modal={false}>
        <Menu.Trigger aria-label={label} className={cn('flex min-h-11 min-w-11 cursor-pointer items-center justify-center gap-2 rounded-button text-ink hover:text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent', className)}>{open ?? <Ellipsis aria-hidden />}</Menu.Trigger>
        <Menu.Portal data-over>
          <Menu.Positioner align="end" sideOffset={4} className="z-50 outline-none">
            <Menu.Popup className="min-w-44 rounded-box border border-line bg-surface py-1 font-text text-ink outline-none">
              {items.map((item) => item.href ? <Menu.LinkItem key={item.label} closeOnClick render={<Link href={item.href} />} className={one}>{item.icon}{item.label}</Menu.LinkItem>
                : <Menu.Item key={item.label} onClick={item.onChoose} className={cn(one, item.danger && 'text-bad')}>{item.icon}{item.label}</Menu.Item>)}
            </Menu.Popup>
          </Menu.Positioner>
        </Menu.Portal>
      </Menu.Root>
    </DirectionProvider>
  )
}
