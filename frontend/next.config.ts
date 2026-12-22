import type { NextConfig } from "next";

// FE-007: no remote images, no asset prefix, no env values in the bundle.
// PLT-018: a standalone server for the container image.
const nextConfig: NextConfig = {
  output: "standalone",
};

export default nextConfig;
