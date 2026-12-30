import { mock } from '../mock.ts'

export type Booking = { id: number; day: string; slot: string; name: string; phone: string }
export const slots = ['08:00', '10:00', '13:00', '15:00']
const kept = mock<Booking>('bookings', [{ day: '2030-03-04', slot: '08:00', name: 'Example guest', phone: '0600000000' }], [['day', 'slot']])

export const addBooking = (b: Omit<Booking, 'id'>) => kept.add(b) !== undefined
export const freeSlots = (day: string) => slots.filter((s) => !kept.all().some((b) => b.day === day && b.slot === s))
export const bookings = () => kept.all()
export const cancelBooking = (id: number) => kept.remove(id)
