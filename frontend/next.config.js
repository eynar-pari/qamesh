/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://localhost:9001/:path*',
      },
    ]
  },
}

module.exports = nextConfig
