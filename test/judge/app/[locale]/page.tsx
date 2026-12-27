import type { Locale } from 'next-intl'
import { getTranslations, setRequestLocale } from 'next-intl/server'
import { Link } from '@/i18n/navigation'
import { button } from '@/components/ui'

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale as Locale)
  const t = await getTranslations('home')
  return (
    <section className="mx-auto max-w-6xl px-6 py-24">
      <h1 className="max-w-2xl font-title text-4xl font-heading md:text-6xl">{t('title')}</h1>
      <p className="mt-4 max-w-xl text-quiet">{t('lead')}</p>
      <Link href="/book" className={`mt-8 ${button}`}>{t('go')}</Link>
    </section>
  )
}
