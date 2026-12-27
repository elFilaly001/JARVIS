import type messages from './messages/en.json'
import type { routing } from './i18n/routing'

// The compiler knows every text: t('home.titel') is an error, not a hole in the page.
declare module 'next-intl' {
  interface AppConfig {
    Locale: (typeof routing.locales)[number]
    Messages: typeof messages
  }
}
