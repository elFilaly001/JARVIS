import { useTranslations } from 'next-intl'
import { Languages } from '@/components/site/languages'
import { Menu } from '@/components/site/menu'
import { Link } from '@/i18n/navigation'

export function Header() {
  const t = useTranslations('site')
  return (
    <header className="relative z-40 border-b border-line bg-paper">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-6 py-4">
        <Link href="/" className="font-title text-xl">{t('name')}</Link>
        <Menu>
          <Languages />
        </Menu>
      </div>
    </header>
  )
}
