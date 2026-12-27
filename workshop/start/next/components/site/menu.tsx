'use client'

import { Menu as Bars, X } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { usePathname } from '@/i18n/navigation'
import { cn } from '@/lib/cn'

/** Fixed: the links of the header. In a row on a wide screen; on a phone behind a button, in a panel that floats ABOVE the page and never pushes it.
 *  The header around it must be `relative`. `className` is for the row of links, `panel` for the look of the panel. */
export function Menu({ children, className, panel }: { children: ReactNode; className?: string; panel?: string }) {
  const id = useId()
  const t = useTranslations('site')
  const path = usePathname()
  const box = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  useEffect(() => setOpen(false), [path])
  useEffect(() => {
    if (!open) return
    const away = (event: PointerEvent) => event.target instanceof Node && !box.current?.contains(event.target) && setOpen(false)
    const escape = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false)
    document.addEventListener('pointerdown', away)
    document.addEventListener('keydown', escape)
    return () => {
      document.removeEventListener('pointerdown', away)
      document.removeEventListener('keydown', escape)
    }
  }, [open])

  return (
    <div ref={box}>
      <button type="button" aria-expanded={open} aria-controls={id} aria-label={t('menu')} onClick={() => setOpen(!open)}
        className="grid size-11 place-items-center rounded-button focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent md:hidden">
        {open ? <X aria-hidden /> : <Bars aria-hidden />}
      </button>
      <nav id={id} data-open={open}
        className={cn('md:flex md:items-center md:gap-7', 'max-md:absolute max-md:inset-x-0 max-md:top-full max-md:hidden max-md:flex-col max-md:gap-4 max-md:border-b max-md:border-line max-md:bg-surface max-md:p-6 max-md:text-ink max-md:shadow-lg max-md:data-[open=true]:flex', className, panel)}>
        {children}
      </nav>
    </div>
  )
}
