# Citadel — Project Specification

**Project:** Citadel\
**Category:** Identity and Access Management (IAM)  
**Primary Role:** Centralized Identity Provider (IdP)  
**Federation Protocol:** SAML 2.0  
**Backend:** Python + FastAPI  
**Database:** PostgreSQL (Neon)  
**ORM:** SQLAlchemy  
**Migrations:** Alembic  
**Status:** Initial development

---

# 1. Project Overview

## 1.1 What is Citadel?

Citadel is a centralized Identity and Access Management (IAM) platform that provides authentication and identity federation for multiple independent applications.

It acts as a central Identity Provider (IdP) using the SAML 2.0 protocol.

Instead of every application maintaining its own authentication system and credentials, applications can delegate user authentication to Citadel.

Citadel authenticates users, manages their central identity, and securely shares approved identity attributes with registered applications.

## 1.2 Project Vision

Build a secure, extensible and production-oriented IAM platform that allows multiple applications to use centralized authentication while maintaining independent application sessions and authorization rules.

The platform should eventually support:

- Centralized user identity management.
- SAML 2.0 Single Sign-On (SSO).
- Application registration and federation configuration.
- Centralized session management.
- Application-level and global logout.
- Centralized security audit logging.
- Administrative management and monitoring.
- Secure communication between Citadel and integrated applications.

## 1.3 Problem Statement

When multiple applications maintain separate authentication systems, several problems arise:

- Users need separate credentials for different applications.
- User information becomes duplicated across systems.
- Authentication logic is implemented repeatedly.
- Managing access across applications becomes difficult.
- Login and logout activity is scattered across multiple systems.
- Centralized monitoring and security auditing become difficult.

Citadel addresses these problems by providing a centralized authentication and identity federation layer.

---

# 2. System Architecture

## 2.1 Main Components

The system consists of three primary components:

### A. Citadel — Identity Provider

Citadel is the central IAM platform.

Responsibilities:

- Maintain central user identities.
- Store password hashes securely.
- Authenticate users.
- Manage Identity Provider sessions.
- Receive SAML authentication requests.
- Generate and digitally sign SAML responses.
- Maintain registered application configurations.
- Manage global logout.
- Receive application login/logout events.
- Maintain centralized audit logs.

### B. Application A — Service Provider

Application A is an independent application that trusts Citadel for authentication.

Responsibilities:

- Initiate SAML authentication.
- Redirect users to Citadel.
- Receive SAML responses through its Assertion Consumer Service (ACS).
- Validate SAML responses.
- Extract approved user attributes.
- Create and maintain its own local session.
- Handle application-local logout.
- Support SAML Single Logout when configured.

### C. Application B — Service Provider

Application B follows the same federation architecture as Application A.

It can use a different technology stack.

For example:

- Application A: Node.js + Express.
- Application B: Python + FastAPI.

Both applications trust Citadel as their central Identity Provider.

---

# 3. Authentication Architecture

## 3.1 SAML 2.0 Single Sign-On

Citadel will use SAML 2.0 as its primary authentication federation protocol.

The platform must implement the Identity Provider role.

Applications integrated with Citadel will implement the Service Provider role.

## 3.2 Authentication Flow

The expected authentication flow is:

1. A user opens Application A.
2. Application A checks whether the user has an active local session.
3. If no session exists, Application A generates a SAML AuthnRequest.
4. Application A redirects the user's browser to Citadel.
5. Citadel receives and validates the authentication request.
6. Citadel checks whether the user already has an active IdP session.
7. If no IdP session exists, Citadel displays its centralized login page.
8. The user enters credentials.
9. Citadel verifies the credentials against its own user database.
10. Passwords are stored as Argon2id hashes and never included in SAML responses.
11. Citadel creates an IdP session.
12. Citadel generates a SAML Response containing approved identity attributes.
13. Citadel digitally signs the response using its private signing key.
14. The browser submits the response to Application A's ACS endpoint.
15. Application A validates the response and assertion.
16. Application A creates its own local application session.

## 3.3 SSO Across Multiple Applications

After authenticating through Application A:

1. The user opens Application B.
2. Application B finds no active local session.
3. Application B sends a SAML AuthnRequest to Citadel.
4. Citadel identifies the existing active IdP session.
5. Citadel does not ask the user to enter credentials again.
6. Citadel generates a new SAML response for Application B.
7. Application B validates the response and creates its own local session.

The user can access multiple applications without repeatedly entering credentials.

**Important:** An IdP session and an SP's local application session are separate sessions.

Citadel must not assume that an active IdP session automatically means every application has an active local session.

## 3.4 Initial SAML Implementation

Implement basic SAML 2.0 authentication between Citadel as the Identity Provider and registered applications as Service Providers.

1. Citadel generates a SAML Response with an assertion containing the user's ID, email and name.
2. Citadel digitally signs the SAML Response, the assertion or both with its RSA private key, according to the selected SAML profile.
3. The browser submits the response to the application's registered Assertion Consumer Service (ACS) endpoint.
4. The application validates the response and assertion, then creates its own local session.

An active Citadel session lets users access other registered applications without entering their credentials again. Keep the initial implementation focused on this flow and apply all essential SAML security validations in Section 4.

---

# 4. SAML Security Requirements

SAML response validation is a critical security responsibility.

Citadel must generate standards-compliant SAML messages. Integrated Service Providers must independently validate them.

The implementation must account for:

- Issuer validation.
- Audience restriction.
- Recipient validation.
- Destination validation.
- Assertion validity period.
- NotBefore and NotOnOrAfter conditions.
- InResponseTo correlation.
- Request and assertion identifiers.
- Assertion replay protection.
- XML digital signature validation.
- Trusted signing certificates.
- Secure handling of XML input.
- Protection against XML signature wrapping attacks.
- Secure handling of authentication state.

## 4.1 RSA Signing

Citadel will use RSA-based XML digital signatures for SAML responses and/or assertions according to the selected SAML profile.

- Citadel holds the private signing key.
- Citadel signs the relevant SAML XML.
- Registered applications receive the corresponding trusted public X.509 certificate.
- Service Providers verify signatures using the trusted certificate.

RSA signatures provide integrity and authenticity. They do not provide confidentiality.

HTTPS/TLS must protect communication in transit.

SAML assertion encryption can be considered separately when application requirements and encryption certificates are established.

## 4.2 Key Management

Generate the local RSA signing key and public certificate with the [Python script](../scripts/generate_saml_certificate.py). See the [local development guide](LOCAL_DEVELOPMENT.md#generate-a-local-saml-signing-certificate) for the command and file locations.

Private keys must:

- Never be committed to Git.
- Never be returned through API responses.
- Never be logged.
- Be stored outside publicly accessible directories.
- Be protected through environment-specific secret management.

Public certificates may be shared with registered Service Providers.

---

# 5. User and Identity Management

Citadel owns the central user identity.

## 5.1 User Registration

A user registration flow should:

1. Accept name, email and password.
2. Validate the input.
3. Normalize the email address.
4. Check whether the email already exists.
5. Hash the password using Argon2id.
6. Store the user in PostgreSQL.
7. Return a safe response without exposing the password or password hash.

## 5.2 User Authentication

During login:

1. Retrieve the user by email.
2. Check that the account is active.
3. Verify the submitted password against the stored Argon2id hash.
4. Apply authentication security controls.
5. Create an IdP session after successful authentication.
6. Record an authentication audit event.

Never store plaintext passwords.

Never return password hashes in API responses.

## 5.3 Identity Attributes

Citadel may provide approved identity attributes through SAML assertions, such as:

- Central user ID.
- Username.
- Email.
- Display name.
- Approved role attributes.

Only attributes required by the target application should be released.

An application's local authorization system must determine what permissions a user receives.

For example, a central `admin` role must not automatically grant unrestricted administrative access in every integrated application.

---

# 6. Application Registration

Citadel must maintain a registry of trusted Service Providers.

Each application should have its own configuration.

Expected information:

- Internal application ID.
- Application name.
- SAML Entity ID.
- Assertion Consumer Service (ACS) URL.
- Single Logout Service (SLO) URL.
- Trusted application certificate, where required.
- Application status.
- Allowed SAML bindings and configuration.
- Creation and update timestamps.

## 6.1 Registration Rules

- Entity IDs must be unique.
- Application endpoints must be validated.
- Only active registered applications can participate in authentication.
- Citadel must not accept arbitrary ACS destinations.
- Application configurations must be protected from unauthorized modification.
- Each application must have an independent identity and configuration.

Do not trust an application identifier merely because it appears in an incoming request body.

---

# 7. Session Management

Citadel must distinguish between central IdP sessions and application-local sessions.

## 7.1 IdP Sessions

An IdP session represents the user's authenticated session with Citadel.

It is responsible for enabling SSO across applications.

An IdP session should track relevant information such as:

- Session ID.
- User ID.
- Session creation time.
- Expiration time.
- Revocation status.
- SAML SessionIndex.
- Relevant authentication context.

## 7.2 Application Sessions

Each Service Provider maintains its own local session.

Citadel maintains a record of application sessions for centralized tracking.

An application session should be associated with:

- User ID.
- Application ID.
- Related IdP session, when applicable.
- SAML SessionIndex.
- Application session reference.
- Login time.
- Logout time.
- Current status.

Example:

User: Jay

| Session | Status |
|---|---|
| Citadel IdP Session | ACTIVE |
| Application A Session | LOGGED_OUT |
| Application B Session | ACTIVE |

Logging out of Application A must not automatically log out the user from Application B.

---

# 8. Logout Architecture

Logout must support two distinct operations.

## 8.1 Application-Local Logout

Application-local logout means the user wants to leave only one application.

Example: The user logs out of Application A.

Expected flow:

1. Application A destroys only its own local session.
2. Application A sends an authenticated logout event to Citadel.
3. Citadel validates the event.
4. Citadel updates the corresponding application session record.
5. Citadel records an audit event.
6. The central IdP session remains active.
7. Application B remains logged in.

**Important:** Ordinary application-local logout must not initiate global SAML Single Logout.

## 8.2 Centralized Logout from Citadel / SAML Single Logout

Centralized logout starts when the user clicks Logout in Citadel. It terminates the current IdP session and initiates logout for the active application sessions associated with it.

Expected flow:

1. The user clicks Logout in Citadel.
2. Citadel identifies the active IdP session.
3. Citadel revokes its central IdP session.
4. Citadel identifies all active application sessions associated with that user and IdP session.
5. Citadel initiates SAML 2.0 Single Logout with participating Service Providers.
6. Citadel sends a SAML LogoutRequest to each associated application's registered SLO endpoint.
7. Each application validates the LogoutRequest.
8. Each application destroys the corresponding local session.
9. Each application returns a SAML LogoutResponse.
10. Citadel validates the responses.
11. Citadel records success or failure for each application.
12. Citadel completes the global logout operation and records the audit event.

## 8.3 Partial Failure Handling

Global logout must not depend on every application responding successfully.

For example:

| Application | Logout Result |
|---|---|
| Application A | SUCCESS |
| Application B | TIMEOUT |
| Application C | SUCCESS |

Failure or unavailability of one application must not prevent logout processing for other applications.

Citadel must:

- Track each application's logout delivery separately.
- Record timeouts and failures.
- Retry eligible failures.
- Maintain a global logout operation status.
- Keep the central IdP session revoked even if an application is temporarily unavailable.

SAML Single Logout is the primary federation protocol for global logout. Application event APIs are not a replacement for SAML SLO.

## 8.4 Initial Implementation Scope

- Implement application-local logout.
- Implement centralized logout initiated from Citadel using SAML 2.0 Single Logout.
- Defer SP-initiated global logout, where a Service Provider starts logout across applications, to a later phase.

---

# 9. Application Event APIs

Citadel will initially expose two inbound application event endpoints.

These endpoints are used by Service Providers to report application-level authentication activity.

## 9.1 Login Event

Endpoint:

`POST /api/v1/events/login`

Purpose:

Receive a successful application login event.

Example conceptual payload:

```json
{
  "event_id": "evt-10001",
  "event_type": "APPLICATION_LOGIN_SUCCESS",
  "application_id": "app-001",
  "user_id": "user-123",
  "application_session_id": "session-a-001",
  "occurred_at": "2026-12-23T09:00:00Z"
}
```

## 9.2 Logout Event

Endpoint:

`POST /api/v1/events/logout`

Purpose:

Receive an application-local logout event.

Example conceptual payload:

```json
{
  "event_id": "evt-10002",
  "event_type": "APPLICATION_LOGOUT",
  "application_id": "app-001",
  "user_id": "user-123",
  "application_session_id": "session-a-001",
  "occurred_at": "2026-12-23T10:00:00Z",
  "reason": "USER_INITIATED"
}
```

These are illustrative payloads. Final schemas must be designed and documented during implementation.

## 9.3 Event Security

Event endpoints must implement:

- Application authentication.
- Application-specific credentials or request signing.
- Timestamp validation.
- Event ID validation.
- Idempotency.
- Payload validation.
- Application ownership verification.
- Safe error responses.
- Audit logging.

An application must not be able to report events for another application.

Duplicate events must not create duplicate audit records or incorrectly change session state.

---

# 10. Database Architecture

Use PostgreSQL as the primary relational database.

Use SQLAlchemy for ORM functionality and Alembic for schema migrations.

Initial expected entities:

## 10.1 users

Stores central user identity and authentication information.

Expected fields:

- id
- name
- email
- password_hash
- is_active
- created_at
- updated_at

## 10.2 roles

Stores centrally defined identity roles.

## 10.3 user_roles

Associates users with roles.

## 10.4 applications

Stores registered Service Providers.

## 10.5 saml_configurations

Stores SAML federation settings for registered applications.

## 10.6 idp_sessions

Stores central Citadel sessions.

## 10.7 application_sessions

Tracks application sessions independently.

## 10.8 audit_logs

Stores security and authentication activity.

## 10.9 logout_requests

Tracks global logout operations.

## 10.10 logout_deliveries

Tracks individual application SLO delivery and response status.

These are the planned logical entities. Their final fields, constraints and relationships should be defined before implementation.

Use foreign keys, indexes, unique constraints and appropriate deletion rules.

Use Alembic migrations for all schema changes.

Do not create production tables through ad-hoc startup table creation.

---

# 11. Audit Logging

Citadel must maintain centralized audit records.

Events should include:

- Successful login.
- Failed login.
- User registration.
- User activation/deactivation.
- Application registration and configuration changes.
- Application login events.
- Application-local logout events.
- Global logout initiation.
- SAML LogoutRequest delivery.
- SAML LogoutResponse receipt.
- Logout failures and timeouts.
- Security-related events.

Audit logs should contain useful metadata such as:

- Event ID.
- Event type.
- User ID, when known.
- Application ID, when applicable.
- Timestamp.
- Result/status.
- Request correlation ID.
- Relevant non-sensitive metadata.

Never log passwords, raw session tokens, private keys or unnecessarily expose full SAML assertions.

The audit system should eventually support append-only or tamper-evident records.

---

# 12. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python |
| API framework | FastAPI |
| Database | PostgreSQL / Neon |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Password hashing | Argon2id |
| Federation | SAML 2.0 |
| XML signing | RSA XML Digital Signature |
| Cryptography | Python cryptography ecosystem |
| Frontend | Next.js / React |
| Styling | Tailwind CSS |
| Testing | Pytest + HTTPX |

Do not introduce additional infrastructure without a clear architectural reason.

Initially, PostgreSQL-backed processing is sufficient for reliable event and logout delivery. Kafka or RabbitMQ can be considered later if scale and operational requirements justify them.

---

# 13. Backend Architecture and Code Organization

Maintain a modular, layered backend.

Expected structure:

```text
citadel/
│
├── app/
│   ├── main.py
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── auth.py
│   │       ├── users.py
│   │       ├── applications.py
│   │       ├── events.py
│   │       ├── saml.py
│   │       └── logout.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   └── exceptions.py
│   │
│   ├── database/
│   │   └── connection.py
│   │
│   ├── models/
│   ├── schemas/
│   ├── repositories/
│   ├── services/
│   └── saml/
│
├── alembic/
├── tests/
├── docs/
├── .env
├── .env.example
├── .gitignore
└── requirements.txt
```

This is the target organization, not a requirement to create every file immediately.

## 13.1 Layer Responsibilities

**API layer**

- Defines HTTP routes.
- Validates incoming requests.
- Handles dependencies.
- Returns appropriate HTTP responses.

**Schema layer**

- Defines request and response structures.
- Performs input validation.
- Prevents sensitive fields from leaking into responses.

**Service layer**

- Implements business logic.
- Coordinates authentication, session management and federation operations.

**Repository layer**

- Handles database queries and persistence.

**Model layer**

- Defines SQLAlchemy database entities.

**Core layer**

- Contains shared configuration, security utilities and application-level exceptions.

**SAML layer**

- Contains SAML-specific message generation, validation, signing and protocol logic.

Keep business logic out of route handlers.

---

# 14. Security Requirements

Security must be considered throughout implementation.

Minimum requirements:

- Argon2id password hashing.
- HTTPS/TLS in deployed environments.
- Secure session handling.
- Secure cookies.
- CSRF protection where applicable.
- Strict SAML validation.
- XML parser hardening.
- Assertion replay protection.
- Application authentication for event APIs.
- Rate limiting for authentication endpoints.
- Protection against brute-force login attempts.
- Input validation.
- Safe database queries through SQLAlchemy.
- Secret and private-key protection.
- No sensitive information in logs.
- Authorization checks on administrative endpoints.
- Strict validation of registered application destinations.

Never implement security-sensitive behavior using assumptions or incomplete validation.

Use established, maintained libraries for standards-heavy functionality wherever practical. Do not invent a custom SAML implementation when a suitable standards-compliant library can be used.

---

# 15. Testing Strategy

The platform must include automated tests.

## 15.1 Authentication Tests

- Successful registration.
- Duplicate email rejection.
- Invalid email rejection.
- Password hashing.
- Successful login.
- Invalid password rejection.
- Inactive user rejection.

## 15.2 Application Tests

- Application registration.
- Duplicate Entity ID rejection.
- Inactive application rejection.
- Application configuration validation.

## 15.3 SAML Tests

- Valid AuthnRequest.
- Invalid request.
- Valid signed SAML response.
- Invalid signature.
- Wrong audience.
- Wrong recipient.
- Expired assertion.
- Replayed assertion.
- Invalid InResponseTo.

## 15.4 Session and Logout Tests

- IdP session creation.
- Application session tracking.
- Application-local logout.
- Application B remains active after Application A local logout.
- Global logout.
- SLO success.
- SLO timeout.
- Partial global logout failure.
- Retry handling.

## 15.5 Event API Tests

- Valid login event.
- Valid logout event.
- Invalid application credentials.
- Duplicate event.
- Invalid timestamp.
- Unknown application.
- Application ownership mismatch.

---

# 16. Admin Dashboard — Future Scope

A Next.js dashboard will eventually provide centralized administrative control.

Expected modules:

- Dashboard overview.
- User management.
- Application management.
- SAML configuration.
- Active IdP sessions.
- Application sessions.
- Login and logout history.
- Audit logs.
- Global logout monitoring.
- SLO delivery status.
- Failed authentication monitoring.

The frontend should consume authenticated Citadel APIs.

## 16.1 Implementation Order

Start with Citadel's own authentication APIs and verify the full flow through the API:

| Endpoint | Purpose |
|---|---|
| `POST /auth/register` | Create a user account and store an Argon2id password hash. |
| `POST /auth/login` | Verify credentials, create an IdP session, and set the browser's session cookie. |
| `GET /auth/me` | Validate the session and return the signed-in user's public account details. |
| `POST /auth/logout` | Revoke the current Citadel session and clear its cookie. |

After this milestone, verify federation with a manually registered dummy Service Provider. Build the admin panel in a later phase.

## 16.2 Admin Access and Application Onboarding

Admins sign in through the same Citadel login flow as other users. Public registration creates regular users. Provision the first admin through a trusted setup process. Each admin API must validate the session and enforce the Citadel admin role on the backend.

The first admin panel feature will be application onboarding:

| Admin page | Planned API | Purpose |
|---|---|---|
| `/admin/applications` | `GET /api/v1/applications` | List registered applications. |
| `/admin/applications/new` | `POST /api/v1/applications` | Register an application with its name, SP Entity ID, ACS URL, SLO URL and public certificate where required. |
| `/admin/applications/{id}` | `GET /api/v1/applications/{id}` | Show the saved configuration and setup instructions for the application developer. |

The setup instructions should link to Citadel's IdP metadata, list the agreed SAML attributes, and explain how the application handles SAML login, logout, and authenticated session events.

---

# 17. Development Principles for Codex

Treat this document as the architectural source of truth.

While implementing Citadel, follow these rules:

1. Understand the existing project before modifying files.
2. Do not replace existing working code without a reason.
3. Do not create unnecessary files or layers.
4. Do not implement multiple major modules in one step.
5. Explain the purpose of each major implementation.
6. Follow the architecture and terminology in this specification.
7. Use SQLAlchemy and Alembic consistently.
8. Do not store plaintext passwords.
9. Do not use JWT as a replacement for SAML federation.
10. Do not treat application-local logout as global logout.
11. Do not treat webhooks as a replacement for SAML Single Logout.
12. Do not trust application-supplied identifiers without authentication and validation.
13. Never expose private keys or secrets.
14. Add tests for security-sensitive and business-critical functionality.
15. Update documentation when architectural decisions change.
16. Do not claim a feature is complete without testing it.
17. Do not introduce Kafka, RabbitMQ, Redis or other infrastructure without justification.
18. Use standards-compliant implementations for SAML and XML signatures.
19. Keep API contracts explicit and versioned.
20. Preserve backward compatibility where practical.
21. Implement basic working functionality first.
22. Defer advanced features and optimization until the basic flow works.
23. Apply all essential security validations from the first implementation.
24. Add advanced features incrementally.
25. Keep implementation decisions aligned with the existing Citadel architecture.
26. Keep the design simple and introduce infrastructure only when a concrete requirement justifies it.

## Implementation Workflow

For each feature:

1. Inspect the existing codebase.
2. Explain the purpose of the feature.
3. Identify affected modules and database entities.
4. Propose the implementation approach.
5. Implement the feature.
6. Add or update tests.
7. Run relevant tests.
8. Report files changed and test results.
9. Update documentation if necessary.

Do not move to the next major feature until the current feature has been reviewed and verified.

---

# 18. Current Development Status

- Citadel registration, login, current-user lookup, and logout are implemented in FastAPI, with corresponding Next.js pages.
- Alembic migrations define the `users` and `idp_sessions` tables. Each environment applies the migrations to its own database.
- A local script generates an encrypted RSA signing key and a public X.509 certificate for the SAML demo.
- `GET /api/iam/metadata` publishes the Identity Provider descriptor, public signing certificate, and SAML login endpoint.
- Citadel can register a test Service Provider from the command line. `GET /api/iam/login` accepts the initial HTTP-Redirect request profile and sends the signed assertion by browser POST to the registered ACS.
- Application C is an independent Express test Service Provider. Its ACS at `POST /api/iam/callback` validates Citadel’s signed assertion before creating a local session.
- Application D runs a second instance of the Express Service Provider with its own Entity ID, ACS and local session cookie. It demonstrates reuse of the Citadel session across applications.
- The next milestone is tracking application sessions through authenticated events, followed by centralized logout.

---

# 19. Definition of the Finished Product

Citadel should ultimately function as a centralized IAM platform capable of:

1. Registering and managing users.
2. Authenticating users centrally.
3. Acting as a SAML 2.0 Identity Provider.
4. Integrating multiple independent Service Providers.
5. Providing Single Sign-On across applications.
6. Managing central IdP sessions.
7. Tracking independent application sessions.
8. Supporting application-local logout.
9. Supporting SAML Single Logout.
10. Maintaining centralized security audit records.
11. Providing an administrative dashboard.
12. Handling security failures and partial federation failures reliably.

**Final product definition:**

Citadel is a centralized Identity and Access Management platform that provides SAML 2.0-based Single Sign-On, federated identity management, independent application session tracking, Single Logout, and centralized security auditing for multiple applications.
