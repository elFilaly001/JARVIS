import { ChevronRight } from 'lucide-react'
import { useTranslations } from 'next-intl'
import { Link } from '@/i18n/navigation'
import { cn } from '@/lib/cn'

/** Fixed: where this page is, for a site that is three levels deep: <Trail places={[{ href: '/books', label: t('books') }, { label: book.title }]} />. Home comes by itself, the last one is this page. */
export function Trail({ places, className }: { places: { href?: string; label: string }[]; className?: string }) {
  const t = useTranslations('parts')
  return (
    <nav aria-label={t('trail')} className={cn('font-text text-sm text-quiet', className)}>
      <ol className="flex flex-wrap items-center gap-x-2">
        {[{ href: '/', label: t('home') }, ...places].map((one, at) => (
          <li key={one.label} className="flex min-h-11 items-center gap-2">
            {at > 0 && <ChevronRight aria-hidden className="size-4 rtl:-scale-x-100" />}
            {one.href ? <Link href={one.href} className="py-2 underline-offset-4 hover:text-accent hover:underline focus-visible:outline-2 focus-visible:outline-accent">{one.label}</Link> : <span aria-current="page" className="text-ink">{one.label}</span>}
          </li>
        ))}
      </ol>
    </nav>
  )
}
