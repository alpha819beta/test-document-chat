/** @type {import('next').NextConfig} */

// Where the Next.js *server* reaches the backend. In Docker Compose this is the
// service name (http://backend:8000); for local dev it defaults to localhost.
// The browser never uses this — it only talks to the Next server, which proxies
// /api/* here. That's what makes the app work from any device without CORS.
const BACKEND = (process.env.BACKEND_INTERNAL_URL || "http://localhost:8000").replace(
  /\/$/,
  "",
);

const nextConfig = {
  // Produces a minimal self-contained server bundle for a small Docker image.
  output: "standalone",
  reactStrictMode: true,
  // ESLint is optional for this project; don't fail the production build on it.
  eslint: { ignoreDuringBuilds: true },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND}/api/:path*` }];
  },
};

module.exports = nextConfig;
