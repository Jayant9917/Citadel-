"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

export default function ActivityPage() {
  const router = useRouter();
  const [entries, setEntries] = useState(null);
  const [applications, setApplications] = useState(null);
  const [applicationError, setApplicationError] = useState(false);
  const [error, setError] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const loading = entries === null && !error;
  const activityRows = (entries ?? []).flatMap((entry) => {
    const login = { ...entry, time: entry.received_at, kind: "login" };
    return entry.logged_out_at
      ? [login, { ...entry, time: entry.logged_out_at, kind: "logout" }]
      : [login];
  }).sort((first, second) => Date.parse(second.time) - Date.parse(first.time));

  useEffect(() => {
    const controller = new AbortController();
    async function load(path, setData, setFailure) {
      try {
        const response = await fetch(path, { cache: "no-store", signal: controller.signal });
        if (controller.signal.aborted) return;
        if (response.status === 401) {
          router.replace("/login?notice=sign-in-required");
          return;
        }
        if (!response.ok) throw new Error("Activity unavailable");
        const activity = await response.json();
        if (!controller.signal.aborted) setData(activity);
      } catch {
        if (!controller.signal.aborted) setFailure(true);
      }
    }
    load("/api/v1/events/me", setEntries, setError);
    load("/api/v1/applications/registered", setApplications, setApplicationError);
    return () => controller.abort();
  }, [refresh, router]);

  function refreshActivity() {
    setEntries(null);
    setError(false);
    setApplications(null);
    setApplicationError(false);
    setRefresh((previous) => previous + 1);
  }

  return (
    <main className="mx-auto min-h-dvh max-w-5xl px-4 py-10 sm:px-8 sm:py-16">
      <nav aria-label="Account navigation" className="flex items-center justify-between border-b border-slate-200 pb-4">
        <span className="font-semibold text-indigo-700">Citadel</span>
        <Link href="/account" className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-indigo-700 hover:border-indigo-400 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-600">
          Account
        </Link>
      </nav>
      <section aria-labelledby="applications-heading" className="mt-8">
        <h2 id="applications-heading" className="text-xl font-semibold tracking-tight">Registered applications</h2>
        {applicationError && <p role="alert" className="mt-3 text-sm text-red-700">Couldn’t load applications. Try Refresh.</p>}
        {applications === null && !applicationError && <p role="status" className="mt-3 text-sm text-slate-600">Loading applications…</p>}
        {applications?.length === 0 && <p className="mt-3 text-sm text-slate-600">No active applications are registered.</p>}
        {!!applications?.length && (
          <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {applications.map((application) => (
              <li key={application.entity_id} className="rounded-xl border border-slate-200 bg-white shadow-sm">
                {application.sign_in_url ? (
                  <a href={application.sign_in_url} target="_blank" rel="noopener noreferrer" className="block rounded-xl p-5 hover:bg-indigo-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600">
                    <h3 className="wrap-break-word font-semibold">{application.name}</h3>
                    <p className="mt-2 wrap-break-word font-mono text-xs text-slate-600">{application.entity_id}</p>
                    <span className="mt-4 inline-block text-sm font-semibold text-indigo-700">
                      Sign in to {application.name} <span aria-hidden="true">↗</span>
                      <span className="sr-only"> (opens in a new tab)</span>
                    </span>
                  </a>
                ) : (
                  <div className="p-5">
                    <h3 className="wrap-break-word font-semibold">{application.name}</h3>
                    <p className="mt-2 wrap-break-word font-mono text-xs text-slate-600">{application.entity_id}</p>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
      <header className="mt-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Application activity</h1>
          <p className="mt-2 text-sm text-slate-600">Recent sign-ins and sign-outs reported by your applications.</p>
        </div>
        <button type="button" disabled={loading} onClick={refreshActivity}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-indigo-700 hover:border-indigo-400 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-600 disabled:opacity-50">
          {loading ? "Loading…" : "Refresh"}
        </button>
      </header>
      <div className="mt-6 overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full min-w-lg text-left text-sm">
          <caption className="sr-only">Application login and logout activity</caption>
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-700">
            <tr>
              {["Application", "Time received", "Role", "Activity"].map((heading) => (
                <th key={heading} scope="col" className="px-5 py-3 font-semibold">{heading}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {activityRows.map((entry) => (
              <tr key={`${entry.application}:${entry.request_id}:${entry.kind}`} className="hover:bg-slate-50">
                <th scope="row" className="px-5 py-4 font-medium">{entry.application}</th>
                <td className="whitespace-nowrap px-5 py-4 text-slate-700">
                  <time dateTime={entry.time}>{new Date(entry.time).toLocaleString()}</time>
                </td>
                <td className="px-5 py-4 text-slate-600">Not reported</td>
                <td className="px-5 py-4">
                  <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${entry.kind === "logout" ? "bg-slate-100 text-slate-700" : "bg-emerald-50 text-emerald-800"}`}>
                    {entry.kind === "logout" ? "Logout successful" : "Login successful"}
                  </span>
                </td>
              </tr>
            ))}
            {!activityRows.length && (
              <tr>
                <td colSpan={4} className="px-5 py-10 text-center text-slate-600">
                  {error ? <span role="alert">Couldn’t load activity. Try Refresh.</span>
                    : <span role="status">{loading ? "Loading activity…" : "No app sign-ins reported yet."}</span>}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <p className="mt-4 text-sm text-slate-600">
        This history shows confirmed sign-ins and reported sign-outs. Role information is unavailable.
      </p>
    </main>
  );
}
