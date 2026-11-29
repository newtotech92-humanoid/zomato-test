/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Railway (or other) API origin for production builds. No trailing slash. */
  readonly VITE_API_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
