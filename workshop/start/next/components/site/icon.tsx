import { cn } from '@/lib/cn'

/** Fixed: an icon of public/icons, in the colour of the text around it. Give it a size: "size-6". It is only decoration: the word stands beside it. */
export function Icon({ name, className }: { name: string; className?: string }) {
  return <span aria-hidden className={cn('inline-block size-6 shrink-0 bg-current', className)} style={{ mask: `url(/icons/${name}.svg) center / contain no-repeat` }} />
}
