'use client'

import { Combobox } from '@base-ui/react/combobox'
import { DirectionProvider } from '@base-ui/react/direction-provider'
import { Check, ChevronsUpDown, X } from 'lucide-react'
import { useLocale, useTranslations } from 'next-intl'
import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'

export type Found = { value: string; label: string }

/** Fixed: choose one of MANY by typing a part of its name (over ten; for fewer take <Choice>). In a form `name` sends the value like any field.
 *  <Finder name="customer" label={t('customer')} options={customers.map((c) => ({ value: String(c.id), label: c.name }))} />. `onChoose` for use outside a form. */
export function Finder({ name, label, options, defaultValue = '', required = false, error, onChoose, className }: {
  name: string; label: string; options: Found[]; defaultValue?: string; required?: boolean; error?: ReactNode; onChoose?: (value: string) => void; className?: string
}) {
  const t = useTranslations('parts')
  const locale = useLocale()
  const icon = 'grid size-11 place-items-center text-quiet hover:text-ink focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent'
  return (
    <DirectionProvider direction={locale === 'ar' ? 'rtl' : 'ltr'}>
      <Combobox.Root items={options} name={name} required={required} defaultValue={options.find((one) => one.value === defaultValue) ?? null} isItemEqualToValue={(a, b) => a.value === b.value} onValueChange={(one) => onChoose?.(one?.value ?? '')}>
        <div className={cn('font-text text-ink', className)}>
          <Combobox.Label className="mb-2 block text-sm font-semibold">{label}</Combobox.Label>
          <Combobox.InputGroup className={cn('flex min-h-11 items-center rounded-box border border-line bg-surface focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent', error && 'border-bad')}>
            <Combobox.Input className="h-11 min-w-0 flex-1 bg-transparent px-3 outline-none" />
            <Combobox.Clear aria-label={t('clear')} className={icon}><X aria-hidden className="size-4" /></Combobox.Clear>
            <Combobox.Trigger aria-label={label} className={icon}><ChevronsUpDown aria-hidden className="size-4" /></Combobox.Trigger>
          </Combobox.InputGroup>
          {error && <p role="alert" className="mt-2 text-sm text-bad">{error}</p>}
        </div>
        <Combobox.Portal data-over>
          <Combobox.Positioner sideOffset={4} className="z-[70] outline-none">
            <Combobox.Popup className="w-(--anchor-width) max-w-(--available-width) rounded-box border border-line bg-surface font-text text-ink">
              <Combobox.Empty><p className="p-3 text-quiet">{t('nothing')}</p></Combobox.Empty>
              <Combobox.List className="max-h-72 overflow-y-auto">
                {(one: Found) => (
                  <Combobox.Item key={one.value} value={one} className="flex min-h-11 cursor-pointer items-center justify-between gap-4 px-3 outline-none data-highlighted:bg-paper data-selected:font-semibold">
                    {one.label}<Combobox.ItemIndicator><Check aria-hidden className="size-4 text-accent" /></Combobox.ItemIndicator>
                  </Combobox.Item>
                )}
              </Combobox.List>
            </Combobox.Popup>
          </Combobox.Positioner>
        </Combobox.Portal>
      </Combobox.Root>
    </DirectionProvider>
  )
}
