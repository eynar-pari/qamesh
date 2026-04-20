/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'https://qamesh-backend-ckys3k6osq-uc.a.run.app/:path*',
      },
    ]
  },
}

module.exports = nextConfig
