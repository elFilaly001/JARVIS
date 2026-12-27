'use client'

import { useLocale, useTranslations } from 'next-intl'
import { usePathname, useRouter } from '@/i18n/navigation'
import { routing } from '@/i18n/routing'
import { cn } from '@/lib/cn'

const nameOf = (locale: string) => {
  const name = new Intl.DisplayNames([locale], { type: 'language' }).of(locale) ?? locale
  return name.charAt(0).toLocaleUpperCase(locale) + name.slice(1)
}

/** Fixed: the languages of the site. The visitor stays on the same page. */
export function Languages({ className }: { className?: string }) {
  const t = useTranslations('site')
  const locale = useLocale()
  const path = usePathname()
  const router = useRouter()
  return (
    <select aria-label={t('language')} value={locale} onChange={(event) => router.replace(path, { locale: event.target.value as typeof locale })}
      className={cn('h-10 rounded-button border border-line bg-transparent px-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent', className)}>
      {routing.locales.map((one) => <option key={one} value={one} lang={one} className="bg-surface text-ink">{nameOf(one)}</option>)}
    </select>
  )
}
