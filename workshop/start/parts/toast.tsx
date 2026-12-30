'use client'

import { Toast } from '@base-ui/react/toast'
import { CircleAlert, CircleCheck, X } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { useCallback } from 'react'
import { createRoot } from 'react-dom/client'
import { cn } from '@/lib/cn'

const box = Toast.createToastManager<{ close: string }>()
let placed = false // one stack for the whole site, beside the page: it stays when the part that spoke goes away

function Stack() {
  const { toasts } = Toast.useToastManager<{ close: string }>()
  return toasts.map((one) => (
    <Toast.Root key={one.id} data-said toast={one} swipeDirection={['down', 'left', 'right']}
      className="absolute inset-x-0 bottom-0 z-[calc(100-var(--toast-index))] rounded-box border border-line bg-dark text-on-dark transition-[transform,opacity] duration-300 [transform:translate(var(--toast-swipe-movement-x),calc(var(--toast-swipe-movement-y)+var(--toast-index)*-0.6rem))_scale(calc(1-var(--toast-index)*0.05))] data-ending-style:opacity-0 data-expanded:[transform:translateY(calc(var(--toast-offset-y)*-1+var(--toast-index)*-0.75rem))] data-limited:opacity-0 data-starting-style:translate-y-full data-starting-style:opacity-0">
      <Toast.Content className="flex items-center gap-3 p-4 transition-opacity data-behind:opacity-0 data-expanded:opacity-100">
        {one.type === 'bad' ? <CircleAlert aria-hidden className="size-5 shrink-0" /> : <CircleCheck aria-hidden className="size-5 shrink-0" />}
        <div className="min-w-0 flex-1 wrap-anywhere"><Toast.Title className="font-semibold" /><Toast.Description className="text-sm" /></div>
        <Toast.Action className="min-h-11 rounded-button px-3 font-semibold underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-current" />
        <Toast.Close aria-label={one.data?.close} className="grid size-11 shrink-0 place-items-center rounded-button focus-visible:outline-2 focus-visible:outline-current"><X aria-hidden className="size-5" /></Toast.Close>
      </Toast.Content>
    </Toast.Root>
  ))
}

/** Fixed: a short message at the edge of the screen, after something was done. Nothing has to be placed for it, and it stays when the page changes.
 *  const say = useSay(); say(t('saved')); say(t('failed'), { bad: true }); say(t('removed'), { more: name, button: t('undo'), onClick: putBack }). A <SendForm> in a window says its `done` this way by itself.
 *  An error in a field stands at the field, never here. */
export function useSay() {
  const t = useTranslations('parts')
  return useCallback((text: string, { bad = false, more, button, onClick }: { bad?: boolean; more?: string; button?: string; onClick?: () => void } = {}) => {
    if (!placed) {
      placed = true
      const at = document.createElement('div')
      at.dataset.over = ''
      document.body.append(at)
      createRoot(at).render(
        <Toast.Provider toastManager={box} limit={3} timeout={6000}>
          <Toast.Viewport className={cn('fixed inset-x-4 bottom-4 z-[60] mx-auto max-w-md font-text sm:start-auto sm:end-6 sm:bottom-6 sm:mx-0 sm:w-full')}><Stack /></Toast.Viewport>
        </Toast.Provider>)
    }
    // the stack listens after it is drawn once
    setTimeout(() => box.add({ title: text, description: more, type: bad ? 'bad' : 'good', priority: bad ? 'high' : 'low', timeout: bad ? 12000 : 6000, data: { close: t('close') }, actionProps: button ? { children: button, onClick } : undefined }), 30)
  }, [t])
}
