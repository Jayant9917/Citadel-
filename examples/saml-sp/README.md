# SAML Service Provider demo

One Express server implementation runs as two independent apps. Each profile has its own registration, callback, and in-memory session store.

| Profile | URL | SAML Entity ID | Command |
|---|---|---|---|
| App C | `http://localhost:4000` | `urn:citadel:app-c` | `npm.cmd start` |
| App D | `http://localhost:4001` | `urn:citadel:app-d` | `npm.cmd run start:app-d` |

Follow the [Citadel setup](../../docs/LOCAL_DEVELOPMENT.md#register-a-test-app-and-configure-saml-sign-in), then run `npm.cmd ci` once from this directory. Start each app in a separate terminal. Use `localhost` consistently so the browser can reuse the Citadel session. Each app receives the SAML response at its own `POST /api/iam/callback`.

Both startup commands optionally load `.env.local`. If you enable [login reporting](../../docs/LOCAL_DEVELOPMENT.md#view-callback-activity-in-citadel), put the separate `APP_C_EVENT_TOKEN` and `APP_D_EVENT_TOKEN` values there or set them in the corresponding terminals. The apps use Citadel’s public certificate from `keys/citadel-signing.crt` at the repository root by default.

After local logout, the app tab returns to [Citadel activity](http://localhost:3000/activity). Set `CITADEL_ACTIVITY_URL` in `.env.local` if the Citadel frontend uses a different address.
