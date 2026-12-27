import type { Locale } from 'next-intl'
import { getTranslations, setRequestLocale } from 'next-intl/server'
import { AccountForm } from '@/components/site/account-forms'
import { Link } from '@/i18n/navigation'

export default async function Page({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale as Locale)
  const t = await getTranslations('account')
  return (
    <section className="mx-auto max-w-md px-6 py-16">
      <h1 className="font-title text-3xl font-heading">{t('register')}</h1>
      <AccountForm fresh={true} />
      <Link href="/login" className="mt-6 inline-block">{t('haveAccount')}</Link>
    </section>
  )
}
