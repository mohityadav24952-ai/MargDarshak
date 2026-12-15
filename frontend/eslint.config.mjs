import { dirname } from "path";
import { fileURLToPath } from "url";
import { FlatCompat } from "@eslint/eslintrc";

const compat = new FlatCompat({ baseDirectory: dirname(fileURLToPath(import.meta.url)) });

const config = [
  { ignores: [".next/**", ".next-verify/**", "node_modules/**", "lib/api/schema.d.ts", "next-env.d.ts", "tests/**", "playwright-report/**"] },
  ...compat.extends("next/core-web-vitals", "next/typescript"),
];
export default config;
