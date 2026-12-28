import { cn } from '@/lib/cn'

/** Fixed: a photo of public/pictures. It fills its box: give the box a size. `focus` is the part that must stay in sight when the box is narrow, like "object-left" for a subject on that side of the photo.
 *  `label` says what it shows, for who can't see it; leave it out when the photo is only there for the mood. Behind words: a nearly closed ground between the photo and the words. */
export function Photo({ name, label = '', focus = 'object-center', first = false, className }: { name: string; label?: string; focus?: string; first?: boolean; className?: string }) {
  return (
    <div className={cn('relative isolate overflow-hidden bg-dark', className)}>
      <img src={`/pictures/${name}.webp`} alt={label} loading={first ? 'eager' : 'lazy'} decoding="async" className={cn('absolute inset-0 size-full object-cover', focus)} />
    </div>
  )
}
