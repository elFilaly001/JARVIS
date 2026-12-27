import { getTranslations } from 'next-intl/server'
import { Languages } from '@/components/site/languages'
import { Menu } from '@/components/site/menu'
import { Link } from '@/i18n/navigation'
import { logout } from '@/lib/account-actions'
import { currentAccount } from '@/lib/accounts'

export async function Header() {
  const t = await getTranslations('menu')
  const account = await currentAccount()
  return (
    <header className="relative z-40 border-b border-line bg-paper">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-6 py-4">
        <Link href="/" className="font-title text-xl">{t('name')}</Link>
        <Menu>
          <Link href="/book">{t('book')}</Link>
          {account?.role === 'admin' && <Link href="/bookings">{t('bookings')}</Link>}
          {account ? <form action={logout}><button className="min-h-11">{t('logout')}</button></form> : <Link href="/login">{t('login')}</Link>}
          <Languages />
        </Menu>
      </div>
    </header>
  )
}
