'use client'

import { animate, inView } from 'motion'
import { useEffect, useRef, type ReactNode } from 'react'

/** Fixed: what stands in it comes in gently when somebody scrolls to it. Nothing moves for who asked for less movement, and without JavaScript it is simply there. */
export function Reveal({ children, className, delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const part = box.current
    if (!part || matchMedia('(prefers-reduced-motion: reduce)').matches || part.getBoundingClientRect().top < innerHeight) return
    part.style.opacity = '0'
    const stop = inView(part, () => {
      animate(part, { opacity: [0, 1], y: [18, 0] }, { duration: 0.7, delay, ease: [0.16, 1, 0.3, 1] })
    }, { margin: '0px 0px -60px 0px' })
    return () => {
      stop()
      part.style.opacity = ''
      part.style.transform = ''
    }
  }, [delay])
  return <div ref={box} className={className}>{children}</div>
}
