import type { ReactNode } from 'react';
import './globals.css';

export const metadata = {
  title: 'TestMaster',
  description: 'Demo',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ru">
      <body className="tm-root">
        {children}
      </body>
    </html>
  );
}
