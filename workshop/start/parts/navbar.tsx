'use client'

import { NavigationMenu } from '@base-ui/react/navigation-menu'
import { ChevronDown, Menu as Bars } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { useEffect, useState, type ReactNode } from 'react'
import { Modal, useClose } from '@/components/site/modal'
import { Link, usePathname } from '@/i18n/navigation'
import { cn } from '@/lib/cn'

/** `links` in a link: they open under it, `text` = a line about each. */
export type NavLink = { href: string; label: string; text?: string; links?: { href: string; label: string; text?: string }[] }

const focus = 'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent'
const on = (path: string, href: string) => path === href || (href !== '/' && path.startsWith(`${href}/`))

function Row({ links, dark, className }: { links: NavLink[]; dark: boolean; className?: string }) {
  const path = usePathname()
  const one = cn('flex min-h-11 items-center gap-1 border-b-2 border-transparent whitespace-nowrap hover:text-accent aria-[current=page]:border-accent', focus, dark && 'hover:text-on-dark hover:underline hover:underline-offset-8 aria-[current=page]:border-on-dark focus-visible:outline-on-dark')
  return (
    <NavigationMenu.Root className={cn('max-md:hidden', className)}>
      <NavigationMenu.List className="flex flex-wrap items-center gap-x-7">
        {links.map((link) => (
          <NavigationMenu.Item key={link.href + link.label}>
            {link.links ? (
              <>
                <NavigationMenu.Trigger className={cn(one, 'cursor-pointer')}>{link.label}<NavigationMenu.Icon className="transition-transform data-popup-open:rotate-180"><ChevronDown aria-hidden className="size-4" /></NavigationMenu.Icon></NavigationMenu.Trigger>
                <NavigationMenu.Content className="p-3">
                  <ul className={cn('grid gap-1', link.links.length > 4 && 'grid-cols-2')}>
                    {link.links.map((sub) => (
                      <li key={sub.href}>
                        <NavigationMenu.Link closeOnClick render={<Link href={sub.href} />} className={cn('grid min-h-11 max-w-72 content-center rounded-box px-3 py-2 hover:bg-paper hover:text-accent', focus)}>
                          <span className="font-semibold">{sub.label}</span>{sub.text && <span className="text-sm text-quiet">{sub.text}</span>}
                        </NavigationMenu.Link>
                      </li>
                    ))}
                  </ul>
                </NavigationMenu.Content>
              </>
            ) : <NavigationMenu.Link render={<Link href={link.href} />} aria-current={on(path, link.href) ? 'page' : undefined} className={one}>{link.label}</NavigationMenu.Link>}
          </NavigationMenu.Item>
        ))}
      </NavigationMenu.List>
      <NavigationMenu.Portal data-over>
        <NavigationMenu.Positioner sideOffset={6} collisionPadding={16} className="z-50 h-(--positioner-height) w-(--positioner-width) max-w-(--available-width)">
          <NavigationMenu.Popup className="h-(--popup-height) w-(--popup-width) rounded-box border border-line bg-surface font-text text-ink transition-opacity duration-200 data-ending-style:opacity-0 data-starting-style:opacity-0"><NavigationMenu.Viewport className="relative size-full overflow-hidden" /></NavigationMenu.Popup>
        </NavigationMenu.Positioner>
      </NavigationMenu.Portal>
    </NavigationMenu.Root>
  )
}

function Long({ links, children }: { links: NavLink[]; children?: ReactNode }) {
  const path = usePathname()
  const close = useClose()
  const [first] = useState(path)
  useEffect(() => {
    if (path !== first) close?.()
  }, [path, first, close])
  const one = cn('flex min-h-12 items-center border-b border-line text-lg hover:text-accent aria-[current=page]:font-semibold aria-[current=page]:text-accent', focus)
  return (
    <>
      <ul>
        {links.map((link) => (
          <li key={link.href + link.label}>
            {link.links ? <p className="pt-5 pb-1 text-sm text-quiet">{link.label}</p> : <Link href={link.href} aria-current={on(path, link.href) ? 'page' : undefined} className={one}>{link.label}</Link>}
            {link.links && <ul>{link.links.map((sub) => <li key={sub.href}><Link href={sub.href} aria-current={on(path, sub.href) ? 'page' : undefined} className={one}>{sub.label}</Link></li>)}</ul>}
          </li>
        ))}
      </ul>
      {children && <div className="flex flex-wrap items-center gap-4">{children}</div>}
    </>
  )
}

/** Fixed: the bar at the top, for components/site/header.tsx; on a phone its links open from the side. Choose what suits this site: `kind` row = the name, the links, the button; centre = the name in the middle; under = the links in a line of their own, for many; quiet = only the name and a menu button on every screen, for few pages and a big first picture.
 *  <Navbar kind="under" name={t('name')} links={[{ href: '/prices', label: t('prices') }, { href: '/services', label: t('services'), links: [{ href: '/services/tyres', label: t('tyres') }] }]} action={{ href: '/book', label: t('book') }}><Languages /></Navbar>
 *  `name` may be the logo. `sticky` keeps it in sight, `dark` puts it on the dark colour. Log in or log out stands in `children`, beside <Languages />. */
export function Navbar({ name, links, action, kind = 'row', sticky = false, dark = false, children, className }: { name: ReactNode; links: NavLink[]; action?: { href: string; label: string }; kind?: 'row' | 'centre' | 'under' | 'quiet'; sticky?: boolean; dark?: boolean; children?: ReactNode; className?: string }) {
  const t = useTranslations('site')
  const button = action && <Link href={action.href} className={cn('flex min-h-11 items-center rounded-button bg-accent px-5 font-semibold whitespace-nowrap text-on-accent', focus)}>{action.label}</Link>
  const home = <Link href="/" className={cn('font-title text-xl', focus)}>{name}</Link>
  const menu = <Modal look="bare" place="side" open={<Bars aria-hidden className="mx-auto" />} name={t('menu')} title={t('menu')} className={cn(kind !== 'quiet' && 'md:hidden')}><Long links={links}>{children}</Long></Modal>
  const rest = <div className="flex items-center gap-4 max-md:hidden">{children}{button}</div>
  return (
    <header className={cn('relative z-40 border-b border-line bg-paper font-text text-ink', dark && 'border-transparent bg-dark text-on-dark', sticky && 'sticky top-0', className)}>
      <div className={cn('mx-auto flex max-w-7xl items-center justify-between gap-6 px-6 py-3', kind === 'centre' && 'md:grid md:grid-cols-[1fr_auto_1fr]')}>
        {kind === 'centre' && <Row links={links} dark={dark} />}
        {home}
        {kind === 'row' && <Row links={links} dark={dark} className="ms-auto" />}
        {kind === 'quiet' ? <div className="flex items-center gap-4"><div className="max-sm:hidden">{button}</div>{menu}</div> : <><div className="flex items-center gap-3 md:hidden">{menu}</div>{kind === 'centre' ? <div className="flex justify-end max-md:hidden">{rest}</div> : rest}</>}
      </div>
      {kind === 'under' && <div className={cn('border-t border-line max-md:hidden', dark && 'border-on-dark/20')}><Row links={links} dark={dark} className="mx-auto max-w-7xl px-6" /></div>}
    </header>
  )
}
