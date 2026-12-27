import { createNavigation } from 'next-intl/navigation'
import { routing } from './routing'

/** Use these instead of the ones of Next.js: they keep the language in the address. */
export const { Link, redirect, usePathname, useRouter } = createNavigation(routing)
