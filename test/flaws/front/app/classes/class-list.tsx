'use client'

import { useEffect, useState } from 'react'
import { getClasses, type GymClass } from '@/lib/api'
import { BookButton } from '../book/book-button'

export function ClassList() {
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(1)
  const [classes, setClasses] = useState<GymClass[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let current = true
    getClasses(page)
      .then((data) => {
        if (!current) return // he went on to another page in the meantime
        setClasses(data.classes)
        setPages(Math.max(1, data.pages))
        setFailed(false)
      })
      .catch(() => {
        if (current) setFailed(true)
      })
    return () => {
      current = false
    }
  }, [page])

  function booked(id: string) {
    setClasses((rows) => rows?.map((row) => (row.id === id ? { ...row, free: row.free - 1 } : row)) ?? null)
  }

  if (failed) return <p role="alert">The classes could not be loaded.</p>
  if (!classes) return <p>Loading ...</p>
  if (classes.length === 0) return <p>There are no classes planned.</p>

  return (
    <section>
      <ul>
        {classes.map((row) => (
          <li key={row.id}>
            {row.title}, {new Date(row.startsAt).toLocaleString()}
            {row.free > 0 ? ` (${row.free} places free)` : ' (full)'}
            <BookButton classId={row.id} full={row.free === 0} onBooked={() => booked(row.id)} />
          </li>
        ))}
      </ul>
      <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}>Back</button>
      <button type="button" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
    </section>
  )
}
