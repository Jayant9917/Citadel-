const apiOrigin = process.env.CITADEL_API_ORIGIN ?? "http://127.0.0.1:8000";

export default {
  redirects() {
    return [{ source: "/", destination: "/register", permanent: false }];
  },
  async rewrites() {
    return [
      { source: "/auth/register", destination: new URL("/auth/register", apiOrigin).href },
      { source: "/auth/login", destination: new URL("/auth/login", apiOrigin).href },
      { source: "/auth/me", destination: new URL("/auth/me", apiOrigin).href },
      { source: "/auth/logout", destination: new URL("/auth/logout", apiOrigin).href },
      { source: "/api/iam/login", destination: new URL("/api/iam/login", apiOrigin).href },
      { source: "/api/iam/logout", destination: new URL("/api/iam/logout", apiOrigin).href },
      { source: "/api/v1/events/me", destination: new URL("/api/v1/events/me", apiOrigin).href },
      { source: "/api/v1/applications/registered", destination: new URL("/api/v1/applications/registered", apiOrigin).href },
      { source: "/api/v1/applications/:path*", destination: `${apiOrigin.replace(/\/$/, "")}/api/v1/applications/:path*` },
    ];
  },
};
