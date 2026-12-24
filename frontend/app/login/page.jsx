"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

const inputClass = "mt-2 w-full rounded-lg border border-slate-400 px-3 py-2.5 outline-offset-4 focus-visible:outline-2 focus-visible:outline-indigo-600";

export default function LoginPage() {
  const router = useRouter();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    if (submitting) return;

    const form = event.currentTarget;
    setSubmitting(true);
    setError("");

    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      if (response.status === 401) {
        setError("Invalid email or password.");
        return;
      }
      if (response.status === 422) {
        setError("Check your email and password and try again.");
        return;
      }
      const profile = await response.json().catch(() => null);
      if (!response.ok || typeof profile?.name !== "string" || typeof profile?.email !== "string") {
        setError("Couldn’t sign in. Try again in a moment.");
        return;
      }
      form.reset();
      router.replace("/account");
    } catch {
      setError("Couldn’t reach AuthBridge. Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
        <p className="mb-3 text-sm font-semibold text-indigo-700">AuthBridge</p>
        <h1 className="text-3xl font-semibold tracking-tight">Sign in</h1>
        <form method="post" onSubmit={handleSubmit} className="mt-7 space-y-5">
          <label className="block text-sm font-medium">
            Email
            <input className={inputClass} name="email" type="email" autoComplete="username" maxLength={255} required />
          </label>
          <label className="block text-sm font-medium">
            Password
            <input className={inputClass} name="password" type="password" autoComplete="current-password" maxLength={128} required />
          </label>
          {error && <p role="alert" className="text-sm font-medium text-red-700">{error}</p>}
          <button type="submit" disabled={submitting} className="w-full rounded-lg bg-indigo-700 px-4 py-3 font-semibold text-white hover:bg-indigo-800 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-600 disabled:bg-indigo-400">
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <Link href="/register" className="mt-5 inline-block text-sm font-semibold text-indigo-700 underline">
          Create an account
        </Link>
      </section>
    </main>
  );
}
