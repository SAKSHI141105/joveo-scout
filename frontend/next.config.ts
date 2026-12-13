import type { NextConfig } from "next";

// When API_PROXY_TARGET is set (as in Codespaces), /api calls go through this app to the
// backend, so the browser only needs the web app's own address.
const proxyTarget = process.env.API_PROXY_TARGET?.replace(/\/$/, "");

const config: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async rewrites() {
    return proxyTarget ? [{ source: "/api/:path*", destination: `${proxyTarget}/api/:path*` }] : [];
  },
};

export default config;
