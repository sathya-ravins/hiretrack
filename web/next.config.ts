import type { NextConfig } from "next";

const config: NextConfig = {
  // A self-contained server bundle for the container image.
  output: "standalone",
  poweredByHeader: false,
  // Builds run on a laptop alongside everything else; two workers is enough.
  experimental: { cpus: 2 },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "same-origin" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};

export default config;
