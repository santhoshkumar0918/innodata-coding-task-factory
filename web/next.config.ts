import type { NextConfig } from "next";

// Normal builds (Vercel, `npm run dev`) are unchanged.
//
// `STATIC_EXPORT=1 npm run build` writes plain files to web/out for static hosting (GitHub Pages).
// Every route is prerendered, so no Node server is needed. Cache Components and partial prefetching
// are not supported with `output: "export"`, so they only apply to the regular server build.
// Set PAGES_BASE_PATH (e.g. /innodata-coding-task-factory) when serving from a project-site sub-path.
const staticExport = process.env.STATIC_EXPORT === "1";
const basePath = process.env.PAGES_BASE_PATH || undefined;

const nextConfig: NextConfig = {
  ...(staticExport
    ? { output: "export" as const, images: { unoptimized: true }, trailingSlash: true, basePath }
    : { cacheComponents: true, partialPrefetching: true }),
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
