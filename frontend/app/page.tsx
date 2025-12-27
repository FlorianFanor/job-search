"use client";

import { useEffect, useState } from "react";

export default function Home() {
  const apiBaseUrl =
    process.env.NEXT_PUBLIC_DJANGO_API_BASE_URL ?? "http://localhost:8000";

  const [message, setMessage] = useState<string>("Loading…");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const run = async () => {
      try {
        const res = await fetch(`${apiBaseUrl}/api/hello/`);
        if (!res.ok) {
          throw new Error(`Request failed: ${res.status} ${res.statusText}`);
        }
        const data: unknown = await res.json();
        const msg =
          typeof (data as { message?: unknown }).message === "string"
            ? (data as { message: string }).message
            : "OK (no message field)";
        setMessage(msg);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    };

    void run();
  }, [apiBaseUrl]);

  return (
    <div className="min-h-screen bg-zinc-50 font-sans text-zinc-900 dark:bg-black dark:text-zinc-50">
      <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-8 px-6 py-16">
        <header className="space-y-2">
          <h1 className="text-3xl font-semibold tracking-tight">
            Next.js (React) + Django
          </h1>
          <p className="text-zinc-600 dark:text-zinc-400">
            This page calls <code className="font-mono">/api/hello/</code> on
            the Django backend.
          </p>
        </header>

        <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
          <div className="text-sm text-zinc-600 dark:text-zinc-400">
            API base URL
          </div>
          <div className="mt-1 font-mono text-sm">{apiBaseUrl}</div>

          <div className="mt-6 text-sm text-zinc-600 dark:text-zinc-400">
            Response
          </div>
          <div className="mt-1 rounded-xl bg-zinc-50 p-4 font-mono text-sm dark:bg-black">
            {error ? `Error: ${error}` : message}
          </div>
        </section>
      </main>
    </div>
  );
}
