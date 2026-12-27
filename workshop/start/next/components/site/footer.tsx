import { useTranslations } from 'next-intl'

export function Footer() {
  const t = useTranslations('site')
  return <footer className="border-t border-line px-6 py-10 text-quiet">{t('name')}</footer>
}
