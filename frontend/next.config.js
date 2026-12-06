/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  typescript: {
    ignoreBuildErrors: false,
  },
  eslint: {
    ignoreDuringBuilds: true,
  },
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
  },
  // Suppress harmless webpack warnings about optional SWC platform binaries
  webpack: (config, { isServer }) => {
    config.infrastructureLogging = { level: 'error' };
    return config;
  },
};

module.exports = nextConfig;
