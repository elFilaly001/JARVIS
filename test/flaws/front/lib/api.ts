import axios from 'axios'

// next.config sends /api on to the back end.
export const api = axios.create({ baseURL: '/api', timeout: 15_000 })

export type GymClass = { id: string; title: string; startsAt: string; free: number }

export async function getClasses(page: number) {
  const { data } = await api.get<{ pages: number; classes: GymClass[] }>('/classes', { params: { page } })
  return data
}

export async function book(classId: string) {
  await api.post('/bookings', { classId })
}

export async function cancel(bookingId: string) {
  const { data } = await api.delete<{ refund: boolean }>(`/bookings/${bookingId}`)
  return data.refund
}
