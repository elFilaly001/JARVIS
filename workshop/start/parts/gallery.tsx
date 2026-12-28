'use client'

import useEmblaCarousel from 'embla-carousel-react'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useLocale, useTranslations } from 'next-intl'
import { Children, useEffect, useState, type ReactNode } from 'react'
import { cn } from '@/lib/cn'

const button = 'grid size-11 place-items-center rounded-button border border-line text-ink hover:border-accent disabled:text-quiet disabled:hover:border-line focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent'

/** Fixed: things beside each other that slide, by finger, by button and with the arrow keys. What each one looks like is up to the page: its children are the slides.
 *  <Gallery label={t('work')} slide="basis-4/5 md:basis-1/2">{works.map((one) => <figure key={one.id}>...</figure>)}</Gallery> */
export function Gallery({ label, children, slide = 'basis-full md:basis-1/2', className }: { label: string; children: ReactNode; slide?: string; className?: string }) {
  const t = useTranslations('parts')
  const direction = useLocale() === 'ar' ? 'rtl' : 'ltr'
  const [box, api] = useEmblaCarousel({ align: 'start', direction })
  const [can, setCan] = useState({ back: false, on: false })
  useEffect(() => {
    if (!api) return
    const look = () => setCan({ back: api.canScrollPrev(), on: api.canScrollNext() })
    look()
    api.on('select', look).on('reInit', look)
    return () => void api.off('select', look).off('reInit', look)
  }, [api])
  const key = (name: string) => {
    if (name === (direction === 'rtl' ? 'ArrowLeft' : 'ArrowRight')) api?.scrollNext()
    if (name === (direction === 'rtl' ? 'ArrowRight' : 'ArrowLeft')) api?.scrollPrev()
  }
  return (
    <section aria-label={label} aria-roledescription="carousel" className={className}>
      <div ref={box} tabIndex={0} onKeyDown={(event) => key(event.key)} className="overflow-hidden focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
        <div className="-ms-6 flex">{Children.map(children, (one) => <div className={cn('min-w-0 shrink-0 grow-0 ps-6', slide)}>{one}</div>)}</div>
      </div>
      <div className="mt-6 flex gap-2">
        <button type="button" aria-label={t('back')} disabled={!can.back} onClick={() => api?.scrollPrev()} className={button}><ArrowLeft aria-hidden className="rtl:rotate-180" /></button>
        <button type="button" aria-label={t('next')} disabled={!can.on} onClick={() => api?.scrollNext()} className={button}><ArrowRight aria-hidden className="rtl:rotate-180" /></button>
      </div>
    </section>
  )
}
