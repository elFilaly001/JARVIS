import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'

/** Fixed: what stands there when there is nothing yet: what will come here, and the way to begin. <Empty title={t('noOrders')} text={t('noOrdersText')}><Link href="/menu">{t('order')}</Link></Empty>. `icon`: one of lucide-react. */
export function Empty({ title, text, icon, children, className }: { title: string; text?: string; icon?: ReactNode; children?: ReactNode; className?: string }) {
  return (
    <div className={cn('grid justify-items-start gap-3 border-y border-line py-12 font-text text-ink [&>svg]:size-8 [&>svg]:text-accent', className)}>
      {icon}<p className="font-title text-xl font-heading">{title}</p>{text && <p className="max-w-prose text-quiet">{text}</p>}{children}
    </div>
  )
}
