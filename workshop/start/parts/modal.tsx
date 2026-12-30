'use client'

import { Dialog } from '@base-ui/react/dialog'
import { Drawer } from '@base-ui/react/drawer'
import { X } from 'lucide-react'
import { useLocale, useTranslations } from 'next-intl'
import { createContext, useContext, useState, type ReactNode } from 'react'
import { cn } from '@/lib/cn'

const Close = createContext<(() => void) | null>(null)
/** Closes the window this part stands in; null outside of one. */
export const useClose = () => useContext(Close)

const back = 'fixed inset-0 z-50 bg-dark/60 transition-opacity duration-200 data-ending-style:opacity-0 data-starting-style:opacity-0'
const sheet = 'overflow-y-auto border-line bg-surface text-start font-text text-ink outline-none transition-[transform,opacity] duration-300 data-swiping:duration-0'
const moved = 'data-ending-style:[transform:var(--away)] data-starting-style:[transform:var(--away)]'

/** Fixed: a button that opens a window over the page, with anything in it. `place`: centre = a question or a short form; side = details or filters, the page stays visible beside it; bottom = a choice on a phone.
 *  <Modal open={t('details')} title={t('order')} text={t('orderText')} place="side">...</Modal>. A <SendForm> in it closes it when it worked; `useClose()` gives a button of yours the same.
 *  `look`: main, quiet (a line around it) or bare (only what you give in `open`, for an icon: then give `name` too). */
export function Modal({ open, name, title, text, place = 'centre', wide = false, look = 'main', className, children }: {
  open: ReactNode; name?: string; title: string; text?: string; place?: 'centre' | 'side' | 'bottom'; wide?: boolean; look?: 'main' | 'quiet' | 'bare'; className?: string; children?: ReactNode
}) {
  const t = useTranslations('parts')
  const left = useLocale() === 'ar'
  const [shown, setShown] = useState(false)
  const Part = place === 'centre' ? Dialog : Drawer
  const button = cn('min-h-11 cursor-pointer rounded-button focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent', look === 'main' && 'bg-accent px-4 font-semibold text-on-accent', look === 'quiet' && 'border border-line px-4 text-ink hover:border-accent', look === 'bare' && 'min-w-11', className)
  const inside = (
    <Close value={() => setShown(false)}>
      <div className="grid gap-6 p-6">
        <div className="flex items-start justify-between gap-4">
          <Part.Title className="font-title text-2xl font-heading">{title}</Part.Title>
          <Part.Close aria-label={t('close')} className="grid size-11 shrink-0 place-items-center rounded-button hover:text-accent focus-visible:outline-2 focus-visible:outline-accent"><X aria-hidden /></Part.Close>
        </div>
        {text && <Part.Description className="text-quiet">{text}</Part.Description>}
        {children}
      </div>
    </Close>
  )
  if (place === 'centre') return (
    <Dialog.Root open={shown} onOpenChange={setShown}>
      <Dialog.Trigger aria-label={name} className={button}>{open}</Dialog.Trigger>
      <Dialog.Portal data-over>
        <Dialog.Backdrop className={back} />
        <Dialog.Popup className={cn(sheet, 'fixed inset-x-4 top-1/2 z-50 mx-auto max-h-[90dvh] max-w-lg -translate-y-1/2 rounded-box border data-ending-style:opacity-0 data-starting-style:opacity-0', wide && 'max-w-3xl')}>{inside}</Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  )
  return (
    <Drawer.Root open={shown} onOpenChange={setShown} swipeDirection={place === 'bottom' ? 'down' : left ? 'left' : 'right'}>
      <Drawer.Trigger aria-label={name} className={button}>{open}</Drawer.Trigger>
      <Drawer.Portal data-over>
        <Drawer.Backdrop className={back} />
        <Drawer.Viewport className={cn('fixed inset-0 z-50 flex', place === 'bottom' ? 'items-end justify-center' : 'items-stretch justify-end')}>
          <Drawer.Popup className={cn(sheet, moved, place === 'bottom' ? 'max-h-[85dvh] w-full max-w-2xl rounded-t-box border-t [--away:translateY(100%)] [transform:translateY(var(--drawer-swipe-movement-y))]'
            : 'h-full w-[min(26rem,calc(100%-3rem))] border-s [--away:translateX(100%)] [transform:translateX(var(--drawer-swipe-movement-x))] rtl:[--away:translateX(-100%)]', wide && place === 'side' && 'w-[min(44rem,calc(100%-3rem))]')}>
            <Drawer.Content>{inside}</Drawer.Content>
          </Drawer.Popup>
        </Drawer.Viewport>
      </Drawer.Portal>
    </Drawer.Root>
  )
}
