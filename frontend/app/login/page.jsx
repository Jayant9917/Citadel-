"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const inputClass = "mt-2 w-full rounded-lg border border-slate-400 px-3 py-2.5 outline-offset-4 focus-visible:outline-2 focus-visible:outline-indigo-600";

export default function LoginPage() {
  const router = useRouter();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    setReady(true);
    setNotice(new URLSearchParams(window.location.search).get("notice"));
  }, []);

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
      const continuation = new URLSearchParams(window.location.hash.slice(1));
      const samlRequest = continuation.get("SAMLRequest");
      if (samlRequest) {
        const params = new URLSearchParams({ SAMLRequest: samlRequest });
        const relayState = continuation.get("RelayState");
        if (relayState !== null) params.set("RelayState", relayState);
        window.location.replace(`/api/iam/login?${params}`);
        return;
      }
      router.replace("/activity");
    } catch {
      setError("Couldn’t reach Citadel. Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center px-4 py-10">
      {["registered", "sign-in-required", "logout-partial", "logout-complete"].includes(notice) && (
        <aside role="status" className="fixed right-4 top-4 z-10 flex max-w-[calc(100%-2rem)] items-start gap-4 rounded-xl border border-indigo-200 bg-white p-4 text-sm text-slate-800 shadow-md sm:max-w-sm">
          <p>{{
            registered: "Account created. Sign in to continue.",
            "sign-in-required": "New to Citadel? Register first. If you already have an account, sign in below.",
            "logout-partial": "Signed out of Citadel. Some tracked application sessions could not be signed out.",
            "logout-complete": "Signed out of Citadel. Logout completed for the tracked application sessions.",
          }[notice]}</p>
          <button type="button" onClick={() => setNotice(null)} className="font-semibold text-indigo-700">Dismiss</button>
        </aside>
      )}
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
        <p className="mb-3 text-sm font-semibold text-indigo-700">Citadel</p>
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
          <button type="submit" disabled={!ready || submitting} className="w-full rounded-lg bg-indigo-700 px-4 py-3 font-semibold text-white hover:bg-indigo-800 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-600 disabled:bg-indigo-400">
            {submitting ? "Signing in…" : "Sign in"}
          </button>
          {!ready && <p role="status" className="text-sm text-slate-600">Waiting for the sign-in form to load. If it stays disabled, refresh this page with JavaScript enabled.</p>}
        </form>
        <Link href="/register" className="mt-5 inline-block text-sm font-semibold text-indigo-700 underline">
          Create an account
        </Link>
      </section>
    </main>
  );
}
