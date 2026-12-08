import type { NextConfig } from "next";

// web/ snakker bare med api/ (docs/moduler.yaml). Nettleseren kaller /api/*, og Next sender
// videre til API-et på samme maskin. Da trengs ingen CORS, og opplasting og .docx går rett gjennom.
const API_URL = process.env.KONTRAKTSSJEKK_API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  devIndicators: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:sti*", destination: `${API_URL}/:sti*` }];
  },
};

export default nextConfig;
