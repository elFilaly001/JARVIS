'use client'

import { Tooltip } from '@base-ui/react/tooltip'
import { PanelLeftClose, PanelLeftOpen } from 'lucide-react'
import { useLocale, useTranslations } from 'next-intl'
import { useSyncExternalStore, type ReactNode } from 'react'
import { Link, usePathname } from '@/i18n/navigation'
import { cn } from '@/lib/cn'

/** `icon`: one of lucide-react, <Users aria-hidden />. `group` = the heading it stands under; links of a group follow each other. */
export type Place = { href: string; label: string; icon?: ReactNode; group?: string }

const listen = (tell: () => void) => {
  window.addEventListener('side', tell)
  return () => window.removeEventListener('side', tell)
}
const closed = () => {
  try { return localStorage.getItem('side') === 'small' } catch { return false }
}

/** Fixed: the frame of a place where somebody works: its pages at the side, on a phone in a row that scrolls. With an `icon` for every link the bar can be made small, and it stays so. `menu="top"` puts them in a row on a wide screen too.
 *  <Workspace label={t('area')} links={[{ href: '/admin', label: t('overview'), icon: <House aria-hidden /> }, { href: '/admin/members', label: t('members'), icon: <Users aria-hidden />, group: t('people') }]}>...</Workspace>, around everything a page draws. Put it into app/[locale]/<area>/layout.tsx when all pages of the area have it. */
export function Workspace({ label, links, menu = 'side', children, className }: { label: string; links: Place[]; menu?: 'side' | 'top'; children: ReactNode; className?: string }) {
  const t = useTranslations('parts')
  const left = useLocale() === 'ar'
  const path = usePathname()
  const now = links.filter((one) => path === one.href || path.startsWith(`${one.href}/`)).sort((a, b) => b.href.length - a.href.length)[0]?.href
  const side = menu === 'side'
  const can = side && links.every((one) => one.icon)
  const small = useSyncExternalStore(listen, closed, () => false) && can
  const turn = () => {
    try { localStorage.setItem('side', small ? 'wide' : 'small') } catch { /* then it is wide again next time */ }
    window.dispatchEvent(new Event('side'))
  }
  const Turn = small ? PanelLeftOpen : PanelLeftClose
  return (
    <Tooltip.Provider delay={200}>
      <div className={cn('mx-auto w-full max-w-7xl px-6 font-text text-ink', side && 'lg:grid lg:gap-10', side && (small ? 'lg:grid-cols-[4rem_minmax(0,1fr)]' : 'lg:grid-cols-[14rem_minmax(0,1fr)]'), className)}>
        <nav aria-label={`${label}, ${t('pages')}`} className={cn('-mx-6 overflow-x-auto border-b border-line px-6', side && 'lg:mx-0 lg:overflow-visible lg:border-e lg:border-b-0 lg:px-0 lg:py-8')}>
          {side && (
            <div className={cn('hidden min-h-11 items-center justify-between lg:mb-3 lg:flex', small && 'lg:justify-center')}>
              {!small && <p className="ps-4 text-sm text-quiet">{label}</p>}
              {can && <button type="button" aria-expanded={!small} aria-label={t(small ? 'wider' : 'smaller')} onClick={turn} className="grid size-11 cursor-pointer place-items-center text-quiet hover:text-accent focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent"><Turn aria-hidden className="size-5 rtl:-scale-x-100" /></button>}
            </div>
          )}
          <ul className={cn('flex', side && 'lg:flex-col')}>
            {links.map((one, at) => (
              <li key={one.href}>
                {side && one.group && one.group !== links[at - 1]?.group && (small ? <hr className="my-2 hidden border-line lg:block" /> : <p className="hidden ps-4 pt-5 pb-1 text-sm text-quiet lg:block">{one.group}</p>)}
                <Tooltip.Root disabled={!small}>
                  <Tooltip.Trigger render={<Link href={one.href} aria-current={one.href === now ? 'page' : undefined} />}
                    className={cn('flex min-h-11 items-center gap-3 border-b-2 border-transparent px-4 whitespace-nowrap hover:text-accent focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent aria-[current=page]:border-accent aria-[current=page]:font-semibold [&_svg]:size-5 [&_svg]:shrink-0', side && 'lg:border-s-2 lg:border-b-0', small && 'lg:justify-center lg:px-0')}>
                    {one.icon}<span className={cn(small && 'lg:sr-only')}>{one.label}</span>
                  </Tooltip.Trigger>
                  <Tooltip.Portal data-over><Tooltip.Positioner side={left ? 'left' : 'right'} sideOffset={8} className="z-50"><Tooltip.Popup className="rounded-box bg-dark px-3 py-2 font-text text-sm text-on-dark">{one.label}</Tooltip.Popup></Tooltip.Positioner></Tooltip.Portal>
                </Tooltip.Root>
              </li>
            ))}
          </ul>
        </nav>
        <div className="min-w-0 py-10">{children}</div>
      </div>
    </Tooltip.Provider>
  )
}
