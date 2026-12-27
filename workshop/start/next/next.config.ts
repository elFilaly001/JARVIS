import type { NextConfig } from 'next'
import createNextIntlPlugin from 'next-intl/plugin'

const safe = [
  { key: 'Content-Security-Policy', value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'" },
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
]

const config: NextConfig = {
  devIndicators: false,
  headers: async () => [{ source: '/:path*', headers: safe }],
}

export default createNextIntlPlugin('./i18n/request.ts')(config)
