# AuthBridge — Instructions for Codex

## Purpose of this project

The user is building AuthBridge primarily to learn Python, FastAPI, and backend development in the Python ecosystem through a real identity management project.

The user is a full-stack developer with approximately one year of development experience. They already know JavaScript, TypeScript, and the MERN stack. Build on that experience when teaching unfamiliar concepts.

Success means both a working AuthBridge platform and the user's ability to understand, explain, implement, and debug its components independently.

## Teaching and collaboration

- Explain the purpose of each feature and how it fits into the system.
- Introduce relevant Python and FastAPI concepts as they arise, including syntax, type annotations, decorators, generators, classes, dependency injection, and exception handling.
- Use comparisons to JavaScript, TypeScript, Express, and MongoDB where they genuinely help. Explain meaningful differences between the ecosystems.
- Walk through important code, its execution flow, and the reasoning behind design decisions at a level appropriate to an experienced JavaScript developer learning Python.
- Develop one feature at a time. Provide opportunities for the user to write code, ask questions, and debug with guidance. Follow the user's preferences about when Codex should implement code directly.
- Explain how to test changes, interpret errors, and verify behavior. Pay particular attention to security-sensitive and business-critical functionality.
- Keep explanations proportionate to the task and avoid introducing unnecessary abstractions or infrastructure.

## Project context

Read `docs/AUTHBRIDGE_PROJECT_SPEC.md` for the architectural source of truth and implementation workflow.

AuthBridge is a centralized SAML 2.0 Identity Provider built using Python, FastAPI, PostgreSQL (Neon), SQLAlchemy, and Alembic. Its intended capabilities include secure central identity management, Argon2id password hashing, application registration, SSO, independent IdP and application sessions, local logout, SAML Single Logout, audit logging, and eventually a Next.js administrative dashboard.

Explain the important IAM, relational database, authentication, authorization, federation, cryptography, session management, and API security concepts alongside their implementations.

Inspect the current code and migrations before starting a feature. Preserve working code and follow the specification's incremental development and testing approach. Verify the current state instead of relying on old status notes.

Whenever continuing this project in a new session, remember that the user's learning is a primary objective throughout development.
