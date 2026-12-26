import { randomBytes, timingSafeEqual, X509Certificate } from "node:crypto";
import { readFileSync } from "node:fs";
import { promisify } from "node:util";
import { InMemoryCacheProvider, SAML } from "@node-saml/node-saml";
import express from "express";
import session from "express-session";

const appId = process.argv[2] ?? "app-c";
const profiles = {
  "app-c": { name: "Application C", port: 4000, key: "APP_C" },
  "app-d": { name: "Application D", port: 4001, key: "APP_D" },
};
if (!Object.hasOwn(profiles, appId)) {
  throw new Error("Choose app-c or app-d.");
}
const { name: appName, port: defaultPort, key: envPrefix } = profiles[appId];
const port = Number(process.env[`${envPrefix}_PORT`] ?? defaultPort);
const entityId = process.env[`${envPrefix}_ENTITY_ID`] ?? `urn:citadel:${appId}`;
const callbackUrl = `http://localhost:${port}/api/iam/callback`;
const idpIssuer = process.env.CITADEL_IDP_ENTITY_ID ?? "urn:citadel:idp:local";
const entryPoint = process.env.CITADEL_IDP_ENTRY_POINT ?? "http://localhost:8000/api/iam/login";
const eventToken = process.env[`${envPrefix}_EVENT_TOKEN`];
const eventUrl = new URL("/api/v1/events/login", entryPoint);
const certificatePath = process.env.CITADEL_IDP_CERT_PATH ??
  new URL("../../keys/citadel-signing.crt", import.meta.url);
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error(`${envPrefix}_PORT must be a valid TCP port.`);
}

const idpCert = new X509Certificate(readFileSync(certificatePath)).toString();
const requestLifetimeMs = 5 * 60 * 1000;
const samlOptions = {
  issuer: entityId,
  audience: entityId,
  idpIssuer,
  entryPoint,
  callbackUrl,
  idpCert,
  wantAssertionsSigned: true,
  wantAuthnResponseSigned: false,
  validateInResponseTo: "always",
  requestIdExpirationPeriodMs: requestLifetimeMs,
  maxAssertionAgeMs: requestLifetimeMs,
  disableRequestedAuthnContext: true,
  identifierFormat: null,
  cacheProvider: new InMemoryCacheProvider({ keyExpirationPeriodMs: requestLifetimeMs }),
};
const saml = new SAML(samlOptions);
const app = express();
app.disable("x-powered-by");
app.use((_request, response, next) => {
  response.set({
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
  });
  next();
});
app.use(session({
  name: `citadel_demo_${appId.replace("-", "_")}`,
  secret: randomBytes(32).toString("base64url"),
  resave: false,
  saveUninitialized: false,
  // This demo binds only to loopback and uses HTTP on localhost.
  cookie: { httpOnly: true, sameSite: "lax", maxAge: 60 * 60 * 1000 },
}));

const htmlEscapes = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (character) => htmlEscapes[character]);
}

function page(content) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>${appName}</title></head><body><main><h1>${appName}</h1>${content}</main></body></html>`;
}

app.get("/", (request, response) => {
  const user = request.session.user;
  response.send(page(user
    ? `<p>Signed in as <strong>${escapeHtml(user.name)}</strong> (${escapeHtml(user.email)}).</p>
      <p>Citadel login report: ${request.session.loginReported ? "Received" : "Not confirmed"}</p>`
    : '<p><a href="/api/iam/login">Sign in with Citadel</a></p>'));
});

app.get("/api/iam/login", async (request, response) => {
  const relayState = randomBytes(32).toString("base64url");
  const requestId = `_${randomBytes(24).toString("hex")}`;
  const initiator = new SAML({ ...samlOptions, generateUniqueId: () => requestId });
  const destination = await initiator.getAuthorizeUrlAsync(relayState, {});
  request.session.pendingLogin = { relayState, requestId };
  await promisify(request.session.save).call(request.session);
  response.redirect(destination);
});

function relayStateMatches(expected, actual) {
  if (typeof actual !== "string") return false;
  const value = Buffer.from(actual);
  const reference = Buffer.from(expected);
  return value.length === reference.length && timingSafeEqual(value, reference);
}

function hasExpectedRecipient(profile, requestId) {
  const confirmations = profile.getAssertion?.()?.Assertion?.Subject?.[0]?.SubjectConfirmation ?? [];
  return confirmations.some((confirmation) => {
    const data = confirmation.SubjectConfirmationData?.[0]?.$;
    return confirmation.$?.Method === "urn:oasis:names:tc:SAML:2.0:cm:bearer"
      && data?.Recipient === callbackUrl
      && data.InResponseTo === requestId
      && Date.parse(data.NotOnOrAfter) > Date.now();
  });
}

app.post("/api/iam/callback", express.urlencoded({ extended: false, limit: "128kb", parameterLimit: 4 }), async (request, response) => {
  const pending = request.session.pendingLogin;
  const { SAMLResponse, RelayState } = request.body ?? {};
  const rejected = () => response.status(400).send(page(
    '<p>Could not verify this sign-in. <a href="/api/iam/login">Try again</a>.</p>',
  ));
  if (!pending || typeof SAMLResponse !== "string" || !relayStateMatches(pending.relayState, RelayState)) {
    return rejected();
  }

  let result;
  try {
    result = await saml.validatePostResponseAsync({ SAMLResponse });
  } catch {
    return rejected();
  }

  const { profile, loggedOut } = result;
  if (!profile || loggedOut || profile.issuer !== idpIssuer || profile.inResponseTo !== pending.requestId
      || !hasExpectedRecipient(profile, pending.requestId)) {
    return rejected();
  }
  const { user_id: id, email, name } = profile.attributes ?? {};
  if (typeof id !== "string" || id !== profile.nameID || typeof email !== "string" || typeof name !== "string") {
    return rejected();
  }

  // Start a fresh local session after authenticating the browser.
  await promisify(request.session.regenerate).call(request.session);
  request.session.user = { id, email, name };
  await promisify(request.session.save).call(request.session);
  if (eventToken) {
    try {
      const report = await fetch(eventUrl, {
        method: "POST",
        headers: { Authorization: `Bearer ${eventToken}`, "Content-Type": "application/json" },
        body: JSON.stringify({ entity_id: entityId, request_id: pending.requestId, user_id: id }),
        redirect: "error",
        signal: AbortSignal.timeout(5000),
      });
      request.session.loginReported = report.status === 204;
    } catch {
      request.session.loginReported = false;
    }
    await promisify(request.session.save).call(request.session);
  }
  response.redirect(303, "/");
});

app.use((error, _request, response, _next) => {
  const status = error.status === 413 ? 413 : 500;
  response.status(status).send(page('<p>Could not complete the request.</p>'));
});

app.listen(port, "127.0.0.1", () => {
  console.log(`${appName} is listening on http://localhost:${port}`);
});
