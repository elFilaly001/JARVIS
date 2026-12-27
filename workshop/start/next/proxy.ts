import createMiddleware from 'next-intl/middleware'
import { routing } from './i18n/routing'

/** Sends every visitor to the page in his language: /en, /fr, /ar. */
export default createMiddleware(routing)

export const config = { matcher: '/((?!api|_next|.*\\..*).*)' }
