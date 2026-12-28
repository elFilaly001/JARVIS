'use client'

import { Check, ChevronDown } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { cn } from '@/lib/cn'

export type Option = { value: string; label: string; lang?: string }

/** Fixed: a list to choose from, in the look of the site. Never a <select>: its open list belongs to the browser and takes no design.
 *  In a form: <Choice name="service" label={t('service')} options={...} defaultValue={state.values.service} />. The value is sent like that of any field.
 *  Outside a form `onChoose` says what was chosen: after a click or Enter, not while the arrow keys walk through the list. `error` is the text under it. `quiet` hides the label from the eye, not from a screen reader. */
export function Choice({ name, label, options, defaultValue = '', empty = '–', error, quiet = false, onChoose, className }: {
  name: string; label: string; options: Option[]; defaultValue?: string; empty?: string; error?: ReactNode; quiet?: boolean; onChoose?: (value: string) => void; className?: string
}) {
  const id = useId()
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const [open, setOpen] = useState(false)
  const [value, setValue] = useState(defaultValue)
  const [before, setBefore] = useState(defaultValue)
  if (before !== defaultValue) { // the page gave another one
    setBefore(defaultValue)
    setValue(defaultValue)
  }
  useEffect(() => {
    if (!open) return
    const inside = box.current?.querySelector<HTMLInputElement>('input:checked') ?? box.current?.querySelector<HTMLInputElement>('input')
    inside?.focus()
    const away = (event: PointerEvent) => event.target instanceof Node && !box.current?.contains(event.target) && setOpen(false)
    document.addEventListener('pointerdown', away)
    return () => document.removeEventListener('pointerdown', away)
  }, [open])
  const close = () => {
    setOpen(false)
    button.current?.focus()
  }
  const chosen = options.find((one) => one.value === value)

  return (
    <div ref={box} className={cn('relative font-text text-ink', className)}
      onKeyDown={(event) => {
        if (!open || (event.key !== 'Escape' && event.key !== 'Enter' && event.key !== 'Tab')) return
        if (event.key !== 'Tab') event.preventDefault()
        if (event.key === 'Enter') onChoose?.(value)
        else if (onChoose) setValue(defaultValue) // left without choosing
        if (event.key === 'Tab') setOpen(false)
        else close()
      }}>
      <span id={`${id}-label`} className={quiet ? 'sr-only' : 'mb-2 block text-sm font-semibold'}>{label}</span>
      <button ref={button} type="button" id={`${id}-button`} aria-expanded={open} aria-controls={id} aria-labelledby={`${id}-label ${id}-button`} onClick={() => setOpen(!open)}
        className="flex min-h-11 w-full items-center justify-between gap-3 rounded-box border border-line bg-surface px-3 text-start text-ink hover:border-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
        <span lang={chosen?.lang}>{chosen?.label ?? empty}</span>
        <ChevronDown aria-hidden className={cn('size-4 shrink-0 text-quiet transition-transform', open && 'rotate-180')} />
      </button>
      <div id={id} role="radiogroup" aria-labelledby={`${id}-label`} hidden={!open}
        className="absolute inset-x-0 top-full z-50 mt-1 max-h-72 min-w-max overflow-y-auto rounded-box border border-line bg-surface">
        {options.map((one) => (
          <label key={one.value} lang={one.lang} onClick={(event) => {
              if (event.detail === 0 || event.target instanceof HTMLInputElement) return // the keyboard, or the second click a label sends to its field
              onChoose?.(one.value)
              close()
            }}
            className="flex min-h-11 cursor-pointer items-center justify-between gap-4 px-3 text-ink hover:bg-paper has-checked:bg-accent has-checked:text-on-accent has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-accent">
            <input type="radio" name={name} value={one.value} checked={one.value === value} className="sr-only"
              onChange={() => setValue(one.value)} />
            {one.label}
            {one.value === value && <Check aria-hidden className="size-4 shrink-0" />}
          </label>
        ))}
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-bad">{error}</p>}
    </div>
  )
}
