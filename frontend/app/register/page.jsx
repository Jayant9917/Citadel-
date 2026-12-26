"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

const inputClass = "mt-2 w-full rounded-lg border border-slate-400 px-3 py-2.5 outline-offset-4 focus-visible:outline-2 focus-visible:outline-indigo-600";

function errorMessage(response, body) {
  if (response.status === 409) {
    return "An account with this email already exists.";
  }
  if (response.status === 422) {
    const messages = {
      name: "Enter a name between 2 and 100 characters.",
      email: "Enter a valid email address.",
      password: "Enter a password between 8 and 128 characters.",
    };
    return messages[body?.detail?.[0]?.loc?.at(-1)] ?? "Check your details and try again.";
  }
  return "We couldn’t create your account. Try again in a moment.";
}

export default function RegisterPage() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [email, setEmail] = useState("");
  const [ready, setReady] = useState(false);

  useEffect(() => setReady(true), []);

  async function handleSubmit(event) {
    event.preventDefault();
    if (submitting) return;

    const form = event.currentTarget;
    const fields = new FormData(form);
    setSubmitting(true);
    setError("");

    try {
      const response = await fetch("/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(fields)),
      });
      const body = await response.json().catch(() => null);
      if (response.status !== 201 || typeof body?.email !== "string") {
        setError(errorMessage(response, body));
        return;
      }
      form.reset();
      setEmail(body.email);
    } catch {
      setError("Couldn’t reach Citadel. Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center px-4 py-10">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
        <p className="mb-3 text-sm font-semibold text-indigo-700">Citadel</p>
        <h1 className="text-3xl font-semibold tracking-tight">
          {email ? "Account created" : "Create your account"}
        </h1>
        {email ? (
          <p role="status" className="mt-4 wrap-break-word text-slate-700">
            Your Citadel account for <strong>{email}</strong> is ready.
          </p>
        ) : (
          <form method="post" onSubmit={handleSubmit} className="mt-7 space-y-5">
            <label className="block text-sm font-medium">
              Full name
              <input className={inputClass} name="name" autoComplete="name" minLength={2} maxLength={100} required />
            </label>
            <label className="block text-sm font-medium">
              Email
              <input className={inputClass} name="email" type="email" autoComplete="email" maxLength={255} required />
            </label>
            <label className="block text-sm font-medium">
              Password
              <input className={inputClass} name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128} aria-describedby="password-help" required />
              <span id="password-help" className="mt-2 block text-sm font-normal text-slate-600">
                Use 8 to 128 characters.
              </span>
            </label>
            {error && <p role="alert" className="text-sm font-medium text-red-700">{error}</p>}
            <button type="submit" disabled={!ready || submitting} className="w-full rounded-lg bg-indigo-700 px-4 py-3 font-semibold text-white hover:bg-indigo-800 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-600 disabled:bg-indigo-400">
              {submitting ? "Creating account…" : "Create account"}
            </button>
            {!ready && <p role="status" className="text-sm text-slate-600">Waiting for the registration form to load. If it stays disabled, refresh this page with JavaScript enabled.</p>}
          </form>
        )}
        <div className="mt-5 text-sm text-slate-700">
          {!email && <span className="mr-2">Already have an account?</span>}
          <Link
            href="/login"
            className="inline-flex rounded-lg border border-slate-300 px-3 py-2 font-semibold text-indigo-700 hover:bg-slate-50 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-600"
          >
            Sign in
          </Link>
        </div>
      </section>
    </main>
  );
}
