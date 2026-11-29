# Platewise frontend (Vite + React)

Component-based Platewise UI matching the Stitch design. Talks to the FastAPI backend for `/meta/*` and `/recommend`.

## Run

1. Start the API: `python -m src.app` (from repo root) on port 8000  
2. Start the UI:

```bash
npm install
npm run dev
```

Open http://127.0.0.1:5173

## Scripts

- `npm run dev` — local Vite server with API proxy  
- `npm run build` — production build to `dist/`  
- `npm run preview` — preview the production build  
