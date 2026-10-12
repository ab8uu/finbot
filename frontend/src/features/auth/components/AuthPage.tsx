import type { ReactNode } from 'react';

interface AuthPageProps {
  title: string;
  children: ReactNode;
}

/** The narrow, centred frame shared by the sign-in, registration and link pages. */
export function AuthPage({ title, children }: AuthPageProps) {
  return (
    <main className="mx-auto max-w-md space-y-6 p-8">
      <h1 className="text-2xl font-bold">{title}</h1>
      {children}
    </main>
  );
}
