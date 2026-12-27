import { cn } from '@/lib/cn'

/** Fixed: a picture of public/pictures, drawn in the main colour of the site. It fills its box: give the box a size.
 *  `flip` turns it around, so that what matters stands on the other side. For a photo of your own, use an <img> in the same place. */
export function Drawing({ name, label = '', flip = false, className }: { name: string; label?: string; flip?: boolean; className?: string }) {
  const light = `url(/pictures/${name}.svg) center / cover no-repeat`
  const places = `url(/pictures/${name}-colour.svg) center / cover no-repeat`
  return (
    <div role={label ? 'img' : undefined} aria-label={label || undefined} aria-hidden={label ? undefined : true} className={cn('relative isolate overflow-hidden bg-white', flip && '-scale-x-100', className)}>
      <div className="absolute inset-0" style={{ background: light }} />
      <div className="absolute inset-0 bg-accent mix-blend-multiply" style={{ mask: places }} />
    </div>
  )
}
