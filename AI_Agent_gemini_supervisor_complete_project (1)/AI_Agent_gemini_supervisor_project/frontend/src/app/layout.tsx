import './globals.css';
import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Supervisor Incident Platform',
  description: 'Supervisor incident dashboard',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
