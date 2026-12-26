"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";

export default function AccountPage() {
  const router = useRouter();
  const [user, setUser] = useState(null);
  const [error, setError] = useState("");
  const [signingOut, setSigningOut] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    async function loadAccount() {
      try {
        const response = await fetch("/auth/me", {
          cache: "no-store",
          signal: controller.signal,
        });
        if (controller.signal.aborted) return;
        if (response.status === 401) {
          router.replace("/login?notice=sign-in-required");
          return;
        }
        if (!response.ok) throw new Error("Account request failed");

        const profile = await response.json();
        if (!controller.signal.aborted) setUser(profile);
      } catch {
        if (!controller.signal.aborted) setError("Couldn’t load your account. Refresh the page to try again.");
      }
    }

    loadAccount();
    return () => controller.abort();
  }, [router]);

  async function handleLogout(acrossApps = false) {
    if (signingOut) return;

    setSigningOut(true);
    setError("");
    try {
      const response = await fetch(acrossApps ? "/api/iam/logout" : "/auth/logout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      if (!response.ok) throw new Error("Logout request failed");
      const result = acrossApps ? await response.json() : null;

      setUser(null);
      router.replace(result
        ? `/login?notice=${result.pending_app_sessions || result.failed_app_sessions ? "logout-partial" : "logout-complete"}`
        : "/login");
    } catch {
      setError("Couldn’t sign out. Try again.");
      setSigningOut(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
        <p className="mb-3 text-sm font-semibold text-indigo-700">Citadel</p>
        <h1 className="text-3xl font-semibold tracking-tight">Your account</h1>
        {user && (
          <dl className="mt-6 space-y-4">
            <div>
              <dt className="text-sm font-medium text-slate-600">Name</dt>
              <dd className="mt-1 wrap-break-word">{user.name}</dd>
            </div>
            <div>
              <dt className="text-sm font-medium text-slate-600">Email</dt>
              <dd className="mt-1 wrap-break-word">{user.email}</dd>
            </div>
          </dl>
        )}
        {user && (
          <Link href="/activity" className="mt-6 inline-block text-sm font-semibold text-indigo-700 underline decoration-indigo-300 underline-offset-4 hover:decoration-indigo-700">
            View sign-in activity
          </Link>
        )}
        {user && (
          <Link href="/admin/applications" className="mt-3 block text-sm font-semibold text-indigo-700 underline underline-offset-4">
            Application administration
          </Link>
        )}
        {error && <p role="alert" className="mt-4 text-sm font-medium text-red-700">{error}</p>}
        {user && (
          <button
            type="button"
            onClick={() => handleLogout()}
            disabled={signingOut}
            className="mt-7 w-full rounded-lg bg-indigo-700 px-4 py-3 font-semibold text-white hover:bg-indigo-800 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-600 disabled:bg-indigo-400"
          >
            {signingOut ? "Signing out…" : "Sign out"}
          </button>
        )}
        {user && (
          <button type="button" disabled={signingOut} onClick={() => handleLogout(true)}
            className="mt-3 w-full rounded-lg border border-slate-300 px-4 py-3 font-semibold text-indigo-700 hover:bg-slate-50 disabled:opacity-50">
            Sign out across apps
          </button>
        )}
        {!user && !error && <p role="status" className="mt-4 text-slate-700">Loading your account…</p>}
      </section>
    </main>
  );
}
