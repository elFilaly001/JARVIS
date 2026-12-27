import { all, isTaken, run } from '../db.ts'

run(`CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, slot TEXT NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL)`)
run('CREATE UNIQUE INDEX IF NOT EXISTS one_a_slot ON bookings (day, slot)')

export type Booking = { id: number; day: string; slot: string; name: string; phone: string }
export const slots = ['08:00', '10:00', '13:00', '15:00']

export function addBooking(b: Omit<Booking, 'id'>): boolean {
  try {
    run('INSERT INTO bookings (day, slot, name, phone) VALUES (?, ?, ?, ?)', b.day, b.slot, b.name, b.phone)
    return true
  } catch (error) {
    if (isTaken(error)) return false
    throw error
  }
}
export const freeSlots = (day: string) => slots.filter((s) => !all<{ slot: string }>('SELECT slot FROM bookings WHERE day = ?', day).some((b) => b.slot === s))
export const bookings = () => all<Booking>('SELECT * FROM bookings ORDER BY day, slot')
export const cancelBooking = (id: number) => run('DELETE FROM bookings WHERE id = ?', id)
