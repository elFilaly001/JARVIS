import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** Joins classes; of two that set the same thing the last one wins. */
export const cn = (...classes: ClassValue[]) => twMerge(clsx(classes))
