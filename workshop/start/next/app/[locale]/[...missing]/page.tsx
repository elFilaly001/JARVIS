import { notFound } from 'next/navigation'

/** An address that isn't there: app/[locale]/not-found.tsx says so, in the language of the visitor. */
export default function Missing() {
  notFound()
}
