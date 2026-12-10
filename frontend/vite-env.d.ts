interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string;
  readonly VITE_MAX_FILE_SIZE_MB: string;
  readonly VITE_ALLOWED_TYPES: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}