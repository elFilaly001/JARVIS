'use client'

import { useLocale, useTranslations } from 'next-intl'
import { Choice } from '@/components/site/choice'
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
    <Choice quiet name="language" label={t('language')} defaultValue={locale} className={cn('w-32 text-sm', className)} options={routing.locales.map((one) => ({ value: one, label: nameOf(one), lang: one }))}
      onChoose={(one) => router.replace(path, { locale: one as typeof locale })} />
  )
}
