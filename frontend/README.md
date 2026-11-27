# Internship Intelligence frontend

Static Vite + React JSX dashboard for a provenance-led internship research ledger. All data is a sample dataset served only through `src/lib/api.js`; there is no backend, auth, database, or required environment variable.

## Local use

```bash
npm install
npm run dev
npm run check:paths
npm run validate
npm run build
npm run preview
```

## Vercel

- Framework Preset: **Vite**
- Root Directory: **`frontend`**
- Install Command: `npm install`
- Build Command: `npm run build`
- Output Directory: `dist`
- Environment variables: none

`vercel.json` supplies the SPA rewrite and security/cache headers. Routes are hash-based, so direct links such as `/#/internships/INT-00421` and refreshes work without server-side routing.

## Sample data

The dataset is illustrative and intentionally local. Replace `src/lib/api.js` when a real API is available; UI components consume only that module.
