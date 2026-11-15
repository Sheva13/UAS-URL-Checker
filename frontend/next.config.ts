import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Skeleton memakai perilaku Next.js standar. Fitur experimental cache-components
  // dimatikan agar route dinamis (/scan/[id]) berperilaku seperti biasa.
  cacheComponents: false,
  partialPrefetching: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
