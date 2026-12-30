import { useTranslations } from 'next-intl'
import { cn } from '@/lib/cn'

/** Fixed: grey lines in the shape of what is coming, for app/[locale]/<page>/loading.tsx or a <Suspense fallback>. <Loading kind="list" lines={6} />; kind: list, text or numbers. Nothing that is there within a blink needs it. */
export function Loading({ kind = 'list', lines = 4, className }: { kind?: 'list' | 'text' | 'numbers'; lines?: number; className?: string }) {
  const t = useTranslations('parts')
  const grey = 'animate-pulse rounded-box bg-line motion-reduce:animate-none'
  return (
    <div role="status" className={cn(kind === 'numbers' ? 'grid grid-cols-2 gap-6 md:grid-cols-4' : 'grid gap-4', className)}>
      <span className="sr-only">{t('loading')}</span>
      {Array.from({ length: lines }, (_, at) => kind === 'list' ? <div key={at} className="flex items-center gap-4 border-b border-line pb-4"><div className={cn(grey, 'size-11')} /><div className="grid flex-1 gap-2"><div className={cn(grey, 'h-4 w-1/2')} /><div className={cn(grey, 'h-3 w-1/3')} /></div></div>
        : <div key={at} className={cn(grey, kind === 'numbers' ? 'h-20' : 'h-4', kind === 'text' && at === lines - 1 && 'w-2/3')} />)}
    </div>
  )
}
