const apiOrigin = process.env.CITADEL_API_ORIGIN ?? "http://127.0.0.1:8000";

export default {
  redirects() {
    return [{ source: "/", destination: "/login", permanent: false }];
  },
  async rewrites() {
    return [
      { source: "/auth/register", destination: new URL("/auth/register", apiOrigin).href },
      { source: "/auth/login", destination: new URL("/auth/login", apiOrigin).href },
      { source: "/auth/me", destination: new URL("/auth/me", apiOrigin).href },
      { source: "/auth/logout", destination: new URL("/auth/logout", apiOrigin).href },
      { source: "/api/iam/login", destination: new URL("/api/iam/login", apiOrigin).href },
    ];
  },
};
