# Citadel

Citadel is a centralized **Identity and Access Management (IAM)** project built around a **SAML 2.0 Identity Provider (IdP)**. Registered applications delegate sign-in to Citadel. A user can sign in once and reuse their Citadel session across applications. Each application acts as a **Service Provider (SP)**, maintains its own session, and decides what the user can access.

Citadel is also a hands-on way to learn Python and FastAPI through a real system. It uses FastAPI and Pydantic for the API, SQLAlchemy and PostgreSQL for persistence, Alembic for migrations, and Next.js, React, and Tailwind CSS for the frontend.

## What works today

| Area | What Citadel does |
|---|---|
| **Account registration** | Validates signup data, normalizes email, stores an Argon2id password hash, and rejects duplicate accounts. |
| **Central sign-in and sign-out** | Creates server-side sessions, identifies returning users through an HTTP-only cookie, and revokes the central session on sign-out. |
| **SAML metadata and sign-in** | Publishes the IdP Entity ID, sign-in URL, and public X.509 certificate. Validates login requests and issues signed assertions to registered applications. |
| **Single Sign-On** | App C and App D demonstrate separate application sessions created from one Citadel sign-in. |
| **Application activity** | Shows confirmed app sign-ins and reported sign-outs in the user’s activity history. |
| **Application-local logout** | Lets users end one application’s session while staying signed in to Citadel and other applications. |
| **Centralized logout for the local demo** | Revokes the Citadel session and sends signed logout requests to the demo apps. Citadel tracks the result for each app session. |
| **Admin onboarding** | Lets authorized administrators register Service Providers, review their Entity ID and callback URL, and enable or disable applications. |

## How Single Sign-On works

1. A user opens App C. The app creates a SAML authentication request and redirects the browser to Citadel.
2. Citadel checks that App C is active and registered, then checks the browser for an active Citadel session. If the session is missing, Citadel prompts the user to sign in.
3. Citadel signs an assertion containing the user’s ID, name, and email. The browser posts the SAML response to App C’s registered **Assertion Consumer Service (ACS)** endpoint.
4. App C verifies the assertion against Citadel’s public certificate and matches it to the original request before creating its own session. App C then reports the successful sign-in to Citadel.
5. When the same user opens App D, Citadel can reuse its central session. App D receives an assertion addressed to App D and creates a separate local session.

## Sessions and logout

Citadel stores central sessions in PostgreSQL and uses a cookie to identify the browser’s session. The Express demo apps maintain their own sessions. This separation gives users distinct sign-out options:

| Action | What happens |
|---|---|
| **Sign out of App C** | App C ends its session and reports the logout. Citadel and App D remain signed in. |
| **Sign out of Citadel** | Citadel revokes its central session. Existing app sessions can continue. |
| **Sign out across apps** | Citadel revokes its central session and attempts to end the associated sessions in the local demo apps. Citadel tracks each app’s result independently. |

The activity page shows successful login and logout reports received from the apps. Citadel ties each report to a registered application and a known sign-in.

## Architecture

- **Frontend:** Next.js handles routing and forwards API requests to FastAPI. React renders registration, sign-in, account details, application activity, and admin onboarding.
- **Backend:** FastAPI routes validate incoming data with Pydantic. Services and repositories coordinate authentication, session tracking, and application registration.
- **Database:** PostgreSQL stores central users, sessions, registered apps, sign-in and sign-out reports, and centralized logout delivery records.
- **Federation:** Citadel holds the private signing key and publishes the public certificate in SAML metadata. Each Service Provider uses that certificate to verify Citadel’s assertions and applies its own authorization rules.

## Project scope

The local App C and App D demo covers cross-app SSO, independent sessions, and centralized logout. Standard Single Logout interoperability with external Service Providers, expanded role management, and a broader security audit dashboard remain planned. See the [project specification](docs/CITADEL_PROJECT_SPEC.md) for the full design.
