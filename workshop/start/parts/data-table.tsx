'use client'

import { columnFilteringFeature, createColumnHelper, createFilteredRowModel, createPaginatedRowModel, createSortedRowModel, filterFn_includesString, globalFilteringFeature, rowPaginationFeature, rowSortingFeature, sortFn_alphanumeric, tableFeatures, useTable } from '@tanstack/react-table'
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react'
import { useLocale, useTranslations } from 'next-intl'
import { useId, useMemo } from 'react'
import { cn } from '@/lib/cn'

export type Row = Record<string, string | number | null>
/** `kind`: number stands at the end of its column, money is in whole cents, day is YYYY-MM-DD. */
export type Column = { key: string; label: string; kind?: 'text' | 'number' | 'money' | 'day' }

const features = tableFeatures({
  rowSortingFeature, columnFilteringFeature, globalFilteringFeature, rowPaginationFeature,
  sortedRowModel: createSortedRowModel(), filteredRowModel: createFilteredRowModel(), paginatedRowModel: createPaginatedRowModel(),
  sortFns: { alphanumeric: sortFn_alphanumeric }, filterFns: { includesString: filterFn_includesString },
})
const helper = createColumnHelper<typeof features, Row>()
const button = 'min-h-11 rounded-button border border-line px-4 text-ink hover:border-accent disabled:text-quiet disabled:hover:border-line focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent'

/** Fixed: a table with search, sorting and pages, in the colours and letters of the site.
 *  <DataTable label={t('orders')} columns={[{ key: 'day', label: t('day'), kind: 'day' }]} rows={listOrders()} currency="EUR" />. The page writes its own heading. */
export function DataTable({ label, columns, rows, currency = 'EUR', size = 10, className }: { label: string; columns: Column[]; rows: Row[]; currency?: string; size?: number; className?: string }) {
  const t = useTranslations('parts')
  const locale = useLocale()
  const id = useId()
  const cells = useMemo(() => helper.columns(columns.map((one) => helper.accessor((row) => row[one.key] ?? '', { id: one.key, header: one.label, sortFn: 'alphanumeric' }))), [columns])
  const table = useTable({ features, columns: cells, data: rows, globalFilterFn: 'includesString', initialState: { pagination: { pageIndex: 0, pageSize: size } } })
  const kinds = new Map(columns.map((one) => [one.key, one.kind ?? 'text']))
  const show = (key: string, value: unknown) => {
    const kind = kinds.get(key)
    if (value === '' || value === null) return '–'
    if (kind === 'money') return new Intl.NumberFormat(locale, { style: 'currency', currency }).format(Number(value) / 100)
    if (kind === 'number') return new Intl.NumberFormat(locale).format(Number(value))
    if (kind === 'day') return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(`${String(value).slice(0, 10)}T00:00:00Z`))
    return String(value)
  }
  const atEnd = (key: string) => kinds.get(key) === 'number' || kinds.get(key) === 'money'
  const found = table.getFilteredRowModel().rows.length
  const pages = Math.max(1, Math.ceil(found / size))
  const page = table.state.pagination.pageIndex

  return (
    <div className={cn('font-text text-ink', className)}>
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <label htmlFor={id} className="mb-2 block text-sm font-semibold">{t('search')}</label>
          <input id={id} type="search" value={String(table.state.globalFilter ?? '')} onChange={(event) => table.setGlobalFilter(event.target.value)}
            className="h-11 w-64 max-w-full rounded-box border border-line bg-surface px-3 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent" />
        </div>
        <p role="status" className="text-sm text-quiet">{t('found', { count: found })}</p>
      </div>
      <div className="overflow-x-auto border-y border-line" tabIndex={0} role="region" aria-label={label}>
        <table className="w-full border-collapse text-start">
          <thead>
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id} className="border-b border-ink">
                {group.headers.map((header) => {
                  const way = header.column.getIsSorted()
                  return (
                    <th key={header.id} scope="col" aria-sort={way === 'asc' ? 'ascending' : way === 'desc' ? 'descending' : 'none'} className="p-0 text-start">
                      <button type="button" onClick={header.column.getToggleSortingHandler()} className={cn('flex min-h-11 w-full items-center gap-2 px-3 text-sm font-semibold hover:text-accent focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent', atEnd(header.id) && 'justify-end')}>
                        <table.FlexRender header={header} />
                        {way === 'asc' ? <ArrowUp aria-hidden className="size-4 text-accent" /> : way === 'desc' ? <ArrowDown aria-hidden className="size-4 text-accent" /> : <ChevronsUpDown aria-hidden className="size-4 text-quiet" />}
                      </button>
                    </th>
                  )
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id} className="border-b border-line last:border-0 hover:bg-surface">
                {row.getAllCells().map((cell) => <td key={cell.id} className={cn('px-3 py-3 align-top', atEnd(cell.column.id) && 'text-end tabular-nums')}>{show(cell.column.id, cell.getValue())}</td>)}
              </tr>
            ))}
            {!found && <tr><td colSpan={columns.length} className="px-3 py-10 text-quiet">{t('nothing')}</td></tr>}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="mt-4 flex items-center gap-4">
          <button type="button" className={button} disabled={page === 0} onClick={() => table.previousPage()}>{t('back')}</button>
          <span className="text-sm text-quiet">{t('page', { page: page + 1, pages })}</span>
          <button type="button" className={button} disabled={page + 1 >= pages} onClick={() => table.nextPage()}>{t('next')}</button>
        </div>
      )}
    </div>
  )
}
