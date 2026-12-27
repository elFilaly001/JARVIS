import { setRequestLocale } from 'next-intl/server'
import type { Locale } from 'next-intl'

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  setRequestLocale((await params).locale as Locale)
  return null
}
