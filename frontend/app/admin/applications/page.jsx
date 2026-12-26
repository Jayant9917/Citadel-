"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const endpoint = "/api/v1/applications";
const inputClass = "mt-2 w-full rounded-lg border border-slate-300 px-3 py-2 focus-visible:outline-2 focus-visible:outline-indigo-600";

export default function AppAdministration() {
  const router = useRouter();
  const [apps, setApps] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const response = await fetch(endpoint, { cache: "no-store", signal: controller.signal });
        if (response.status === 401) return router.replace("/login?notice=sign-in-required");
        if (response.status === 403) {
          setError("Administrator access is required to manage applications.");
          return;
        }
        if (!response.ok) throw new Error();
        setApps(await response.json());
      } catch {
        if (!controller.signal.aborted) setError("Couldn’t load registered applications.");
      }
    }
    load();
    return () => controller.abort();
  }, [router]);

  async function save(path, method, data) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(path, {
        method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
      });
      if (response.status === 401) {
        router.replace("/login?notice=sign-in-required");
        return false;
      }
      const body = await response.json();
      if (!response.ok) {
        setError(typeof body.detail === "string" ? body.detail : "Check the Entity ID and ACS URL.");
        return false;
      }
      setApps(previous => method === "POST"
        ? [...previous, body].sort((first, second) => first.name.localeCompare(second.name))
        : previous.map(app => app.id === body.id ? body : app));
      return true;
    } catch {
      setError("Couldn’t save this application. Try again.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function register(event) {
    event.preventDefault();
    const form = event.currentTarget;
    if (await save(endpoint, "POST", Object.fromEntries(new FormData(form)))) form.reset();
  }

  return (
    <main className="mx-auto min-h-dvh max-w-5xl px-4 py-10 sm:px-8">
      <nav><Link href="/account" className="font-medium text-indigo-700 underline">Back to account</Link></nav>
      <h1 className="mt-5 text-3xl font-semibold tracking-tight">Application administration</h1>
      {error && <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {!apps && !error && <p role="status" className="mt-4 text-slate-600">Loading applications…</p>}
      {apps && (
        <div className="mt-6 grid gap-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
          <form onSubmit={register} className="self-start space-y-4 rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-lg font-semibold">Register a Service Provider</h2>
            <label className="block text-sm font-medium">Application name<input name="name" className={inputClass} maxLength={100} required /></label>
            <label className="block text-sm font-medium">Entity ID<input name="entity_id" className={inputClass} maxLength={1024} required /></label>
            <label className="block text-sm font-medium">ACS URL<input name="acs_url" className={inputClass} type="url" maxLength={2048} required /></label>
            <button disabled={busy} className="rounded-lg bg-indigo-700 px-4 py-2.5 font-semibold text-white disabled:opacity-50">Register application</button>
          </form>
          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-lg font-semibold">Registered applications</h2>
            {apps.length === 0 && <p className="mt-3 text-sm text-slate-600">No applications registered.</p>}
            <ul className="mt-2 divide-y divide-slate-200">
              {apps.map(app => (
                <li key={app.id} className="py-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="font-semibold">{app.name}</h3>
                    <button type="button" disabled={busy} onClick={() => save(`${endpoint}/${app.id}`, "PATCH", { is_active: !app.is_active })}
                      className="rounded-md border border-slate-300 px-2.5 py-1 text-sm font-medium text-indigo-700 disabled:opacity-50">
                      {app.is_active ? "Disable" : "Enable"}
                    </button>
                  </div>
                  <dl className="mt-2 space-y-1 text-sm text-slate-600">
                    <div className="wrap-break-word"><dt className="inline font-medium">Entity ID </dt><dd className="inline">{app.entity_id}</dd></div>
                    <div className="wrap-break-word"><dt className="inline font-medium">ACS </dt><dd className="inline">{app.acs_url}</dd></div>
                    <div><dt className="inline font-medium">Status </dt><dd className="inline">{app.is_active ? "Active" : "Disabled"}</dd></div>
                  </dl>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </main>
  );
}
