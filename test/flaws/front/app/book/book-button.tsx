'use client'

import { isAxiosError } from 'axios'
import { useState } from 'react'
import { book } from '@/lib/api'

type Props = { classId: string; full: boolean; onBooked: () => void }

export function BookButton({ classId, full, onBooked }: Props) {
  const [state, setState] = useState<'ready' | 'sending' | 'booked'>('ready')
  const [message, setMessage] = useState('')

  async function onClick() {
    setState('sending')
    setMessage('')
    try {
      await book(classId)
      setState('booked')
      onBooked()
    } catch (error) {
      setState('ready')
      setMessage((isAxiosError<{ message?: string }>(error) && error.response?.data?.message) || 'That did not work. Try again.')
    }
  }

  if (state === 'booked') return <span role="status">Booked</span>
  return (
    <>
      <button type="button" disabled={full || state === 'sending'} onClick={onClick}>Book</button>
      {message && <p role="alert">{message}</p>}
    </>
  )
}
