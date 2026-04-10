/** @type {import('next').NextConfig} */
const nextConfig = {
  images: {
    // Allow next/image to serve images from the local public/ folder without
    // needing a remote domain. Fine for local/dev deployments.
    unoptimized: true,
  },
}

module.exports = nextConfig
