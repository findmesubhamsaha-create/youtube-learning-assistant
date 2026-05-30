import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  /**
   * Proxy /api/* requests through the Next.js dev server to the FastAPI backend.
   *
   * BACKEND_URL is a server-side env var (no NEXT_PUBLIC prefix).  Inside
   * Docker it is set to http://app:8000 (internal service name).  Locally it
   * defaults to http://localhost:8000.
   *
   * The browser only ever calls localhost:3000/api/... — it never sees the
   * internal Docker hostname, which it would not be able to resolve.
   */
  async rewrites() {
    const backendUrl = process.env.BACKEND_URL ?? 'http://localhost:8000'
    return [
      {
        source: '/api/:path*',
        destination: `${backendUrl}/api/:path*`,
      },
    ]
  },
}

export default nextConfig
