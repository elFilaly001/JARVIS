import type { ReactNode } from 'react';
import './globals.css';

export const metadata = { title: 'Garage' };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="mx-auto max-w-3xl p-6 text-gray-900">{children}</body>
    </html>
  );
}
