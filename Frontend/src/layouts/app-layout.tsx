import { AppTopbar } from "./app-topbar";

export function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-background">
      <AppTopbar />
      <main className="mx-auto max-w-7xl px-4 py-5 sm:px-8 sm:py-8">
        {children}
      </main>
    </div>
  );
}
