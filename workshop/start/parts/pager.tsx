import { useTranslations } from 'next-intl'
import { Link } from '@/i18n/navigation'
import { cn } from '@/lib/cn'

/** Fixed: the pages of a long list that the server cuts into pieces (LIMIT and OFFSET), as links, so that "back" and sharing work. A <DataTable> has its own.
 *  <Pager page={page} pages={pages} path="/orders" keep={{ q }} />: the page reads searchParams.page. */
export function Pager({ page, pages, path, keep = {}, className }: { page: number; pages: number; path: string; keep?: Record<string, string | undefined>; className?: string }) {
  const t = useTranslations('parts')
  if (pages < 2) return null
  const near = [...new Set([1, page - 1, page, page + 1, pages])].filter((n) => n >= 1 && n <= pages)
  const to = (n: number) => ({ pathname: path, query: { ...Object.fromEntries(Object.entries(keep).filter(([, v]) => v)), page: String(n) } })
  const one = 'grid min-h-11 min-w-11 place-items-center rounded-button px-2 hover:text-accent focus-visible:outline-2 focus-visible:outline-accent aria-[current=page]:bg-accent aria-[current=page]:text-on-accent'
  return (
    <nav aria-label={t('page', { page, pages })} className={cn('flex flex-wrap items-center gap-1 font-text text-ink', className)}>
      {page > 1 && <Link href={to(page - 1)} rel="prev" className={one}>{t('back')}</Link>}
      {near.map((n, at) => <span key={n} className="contents">{at > 0 && n - near[at - 1] > 1 && <span aria-hidden className="px-1 text-quiet">…</span>}<Link href={to(n)} aria-current={n === page ? 'page' : undefined} className={cn(one, n !== page && n !== 1 && n !== pages && 'max-sm:hidden')}>{n}</Link></span>)}
      {page < pages && <Link href={to(page + 1)} rel="next" className={one}>{t('next')}</Link>}
    </nav>
  )
}
