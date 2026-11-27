# Release Report — Internship Intelligence Frontend

Date: 2026-11-27

Scope: `frontend/` only. No backend, auth, database, environment variables, or new runtime dependencies were added.

## Verdict

PASS. The production build, data validator, path checks, browser behavior suite, forced error/empty-state tests, and Lighthouse category targets all pass. The app is ready for Vercel with Root Directory `frontend`, framework `vite`, build command `npm run build`, and output directory `dist`.

## Targets and evidence summary

| Area | Target | Result |
| --- | --- | --- |
| Install | Clean install succeeds | PASS — `npm ci` exit 0, 0 vulnerabilities |
| Dependencies | Only React/Vite tooling | PASS — `react@19.3.1`, `react-dom@19.3.1`, `vite@8.3.8` |
| Data validation | 0 issues | PASS — `npm run validate` exit 0 |
| Path/import safety | No broken or case-unsafe paths | PASS — `npm run check:paths` exit 0 |
| Production build | Exit 0 | PASS — `npm run build` exit 0 |
| Preview HTTP | 200 | PASS — `/` and `/robots.txt` both 200 |
| Browser behavior | All Phase 6 checks PASS | PASS — 29/29 Playwright checks |
| Error/empty states | Designed fallback and recovery | PASS — 2/2 forced-state checks |
| Deep links | Direct refresh works | PASS — `/#/internships/INT-00421` and mobile close verified |
| Lighthouse mobile | All categories >= 90 | PASS — 96 / 100 / 100 / 100 |
| Lighthouse desktop | All categories >= 90 | PASS — 99 / 100 / 100 / 100 |

## Environment

```text
$ node --version
v26.13.0

$ npm --version
11.17.0

$ npx --no-install playwright --version
Version 1.65.1
```

Browser binaries checked:

```text
C:\Program Files\Google\Chrome\Application\chrome.exe => True
C:\Program Files (x86)\Google\Chrome\Application\chrome.exe => False
C:\Users\karti\AppData\Local\Google\Chrome\Application\chrome.exe => False
C:\Program Files\Microsoft\Edge\Application\msedge.exe => False
C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe => True
C:\Users\karti\AppData\Local\ms-playwright\chromium-1255\chrome-win64\chrome.exe => True
```

Lighthouse availability:

```text
$ npx --no-install lighthouse --version
npm error npx canceled due to missing packages and no YES option: ["lighthouse@13.6.0"]

$ npx --yes lighthouse@13.6.0 --version
13.6.0
VERSION_EXIT=0
```

No project dependency was added; Lighthouse was executed from the npx cache.

## Phase 1 — Setup, install, build, preview

```text
$ npm ci

added 18 packages, and audited 19 packages in 4s

8 packages are looking for funding
  run `npm fund` for details

found 0 vulnerabilities

CI_EXIT=0
```

```text
$ npm ls --depth=0
internship-intelligence-frontend@1.0.0 C:\Users\karti\Downloads\Cipher-coding\internship-intelligence\frontend
+-- react-dom@19.3.1
+-- react@19.3.1
`-- vite@8.3.8

EXIT=0
```

```text
$ npm ls --depth=0
C:\Users\karti\Downloads\Cipher-coding\internship-intelligence
`-- (empty)

$ git ls-files frontend/package-lock.json
frontend/package-lock.json

$ git check-ignore -v frontend/dist frontend/node_modules frontend/.env.local
frontend/.gitignore:1:dist/	frontend/dist
frontend/.gitignore:2:node_modules/	frontend/node_modules
frontend/.gitignore:3:.env*	frontend/.env.local
```

Initial preview check:

```text
$ npm run preview -- --host 127.0.0.1 --port 4173
HTTP_STATUS=200 BYTES=995
```

## Phase 2 — Paths, imports, and Vite base

Added `scripts/check-paths.mjs` and `"check:paths": "node scripts/check-paths.mjs"`. Removed the hardcoded `base: '/'` from `vite.config.js`.

Final output:

```text
$ npm run check:paths

> internship-intelligence-frontend@1.0.0 check:paths
> node scripts/check-paths.mjs

PASS relative-imports: checked 41 code files
PASS unsafe-paths: checked 44 source files
PASS root-assets: checked root-relative src/href/url references
PASS vite-base: confirmed no hardcoded base
check:paths passed
PATHS_EXIT=0
```

## Phase 3 — Vercel configuration and deep links

`frontend/vercel.json` was validated and contains:

```json
{
  "framework": "vite",
  "buildCommand": "npm run build",
  "outputDirectory": "dist",
  "rewrites": [
    {
      "source": "/(.*)",
      "destination": "/index.html"
    }
  ],
  "headers": [
    {
      "source": "/assets/(.*)",
      "headers": [
        {
          "key": "Cache-Control",
          "value": "public, max-age=31536000, immutable"
        }
      ]
    },
    {
      "source": "/(.*)",
      "headers": [
        {
          "key": "X-Content-Type-Options",
          "value": "nosniff"
        },
        {
          "key": "X-Frame-Options",
          "value": "DENY"
        },
        {
          "key": "Referrer-Policy",
          "value": "strict-origin-when-cross-origin"
        }
      ]
    }
  ]
}
```

Deep-link routing fixes:
- Unknown routes and extra path parts render the designed `NotFound` view.
- `navigate(..., { replace: true })` now dispatches `hashchange` after `replaceState`.
- Direct refresh of `/#/internships/INT-00421` opens the correct drawer in browser verification.

## Phase 4 — Metadata, fonts, and assets

`index.html` now has title, description, theme color, viewport, OG/Twitter title and description, escaped Google Fonts URL with `display=swap`, favicon, and a `<noscript>` message. `favicon.svg` and `robots.txt` are served from `public/`.

Final preview asset checks:

```text
PREVIEW_HTTP=200
ROBOTS_HTTP=200
User-agent: *
Allow: /
```

## Phase 5 — Data consistency

Added `scripts/validate-data.mjs`, `"validate"`, and `"prebuild"` so `npm run build` validates data first.

```text
$ npm run validate

> internship-intelligence-frontend@1.0.0 validate
> node scripts/validate-data.mjs

PASS counts: internships=54 companies=24 crawl_runs=15 link_checks=54 source_records=108
PASS missing_null_counts: stipend_min=11 stipend_max=11 currency=11 duration_months=16 deadline=19 experience=22
validation passed: 0 issues
VALIDATE_EXIT=0
```

Data corrections made:
- Internship IDs normalized to `INT-00401`–`INT-00454`; `INT-00421` now exists.
- All fake `example.com` apply/source/redirect URLs replaced with real HTTPS company/ATS URLs; `redirect_to` is null unless actually redirected.
- `open_roles` derived from live internship counts; `api.js` `sample_roles` matches.
- `field_provenance` emits only non-null valid fields.
- Date ordering enforced and link checks placed after discovery.
- Overview totals, ATS breakdown, link health, 30-day series, median, new companies, verifiedAt, and pipeline stages computed from arrays.
- `duplicate_count === source_records.length`; content hashes use `fnv1a64:`.

## Phase 6 — UI, behavior, and accessibility hardening

Runtime/data fixes:
- Added injectable clock (`src/lib/clock.js`) and `window.__setNow__` for deterministic date tests.
- Added `ErrorBoundary` with designed fallback and Reload action.
- Fixed relative time and UTC deadline/day calculations.
- Hardened `localStorage` reads/writes with sanitization and failure toasts.
- Prevented stale/deadline/sort/company counts from disagreeing with raw arrays.
- Guarded null skills, source records, ATS, status, provenance, link history, and empty chart data.
- Added loading/error/unknown-record states for company and internship drawers.
- Fixed duplicate IDs and keyboard shortcut behavior in fields/modals.
- Fixed drawer ARIA/focus trap/restore and palette ARIA roles.
- Restored focus-visible rings, fixed low-contrast `--ink-faint`, and removed horizontal overflow at 360px.
- Increased mobile touch targets to at least 40px, including chart bar hit areas.
- Added a real `<main>` landmark and matching accessible names.
- Added `public/robots.txt`.

Browser suite against the production preview:

```text
$ node phase6.cjs
PASS view overview renders without console/network/bad-string issues :: domBytes=3381
PASS view #/internships renders without console/network/bad-string issues :: domBytes=2831
PASS view #/companies renders without console/network/bad-string issues :: domBytes=1968
PASS view #/pipeline renders without console/network/bad-string issues :: domBytes=1965
PASS view #/saved renders without console/network/bad-string issues :: domBytes=606
PASS mobile 360 width renders without console/network/bad-string issues :: domBytes=2732
PASS initial internship count matches raw array :: count=54
PASS search count matches raw array :: python=18
PASS ATS filter count matches raw array :: greenhouse=12
PASS sort by company matches raw array :: first10=INT-00419,INT-00443,INT-00447,INT-00423,INT-00409,INT-00433,INT-00402,INT-00450,INT-00426,INT-00411
PASS pagination and page-size changes match raw array :: page=2 rows=20
PASS filter chips are removable and Clear all resets :: chip removal and clear all verified
PASS persisted filters survive a refresh :: live=36
PASS direct deep link opens drawer with provenance, link health, dedup and copy :: copied=fnv1a64:fbde9a62
PASS drawer closes with Escape and restores focus :: focus trap and restore verified
PASS mobile close bar closes drawer :: mobile close verified
PASS apply/company/source links use noopener noreferrer :: checked=4
PASS save, notes, status and CSV export work with escaped CSV :: rows=2, csvBytes=417
PASS app works with localStorage blocked :: render and failure toast verified
PASS keyboard shortcuts work and do not fire while typing :: j moved 0->1; input guard verified
PASS command palette traps focus and closes with Escape :: focus and Escape verified
PASS ARIA tabs and table header scopes are present :: {"tablists":2,"tabs":10,"panel":1,"colHeaders":8,"rowHeaders":20}
PASS fixed now injection produces deterministic relative time :: discovered_at=2026-11-13T08:37:19.299Z
PASS loading skeleton renders on first load :: skeletons=1
PASS no horizontal scroll at 360px :: {"scrollWidth":360,"innerWidth":360}
PASS no horizontal scroll at 768px :: {"scrollWidth":768,"innerWidth":768}
PASS no horizontal scroll at 1280px :: {"scrollWidth":1280,"innerWidth":1280}
PASS no horizontal scroll at 1920px :: {"scrollWidth":1920,"innerWidth":1920}
PASS mobile touch targets are at least 40px :: all visible targets >= 40px
SUMMARY pass=29 fail=0
BROWSER_EXIT=0
```

The fixed-now timestamp varies per rebuild because discovery data is generated relative to build time; the deterministic-label check passed in each final run.

Forced state checks:

```text
$ node phase6-states.cjs
PASS ErrorBoundary renders designed fallback with Reload :: bodyBytes=124
PASS empty result state renders and recovers :: recovered=54
SUMMARY pass=2 fail=0
STATES_EXIT=0
```

## Phase 7 — Lighthouse

Executed against the final production preview with `CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe`.

```text
$ npx --yes lighthouse@13.6.0 http://127.0.0.1:4187/
MOBILE_LH_EXIT=0

$ npx --yes lighthouse@13.6.0 http://127.0.0.1:4187/ --preset=desktop
DESKTOP_LH_EXIT=0

MOBILE performance=96 accessibility=100 best-practices=100 seo=100 CLS=0.002 LCP=2.7 s
DESKTOP performance=99 accessibility=100 best-practices=100 seo=100 CLS=0.021 LCP=0.8 s
SCORES_EXIT=0
```

## Phase 8 — Final build and path checks

```text
$ npm run build

> internship-intelligence-frontend@1.0.0 prebuild
> npm run validate

> internship-intelligence-frontend@1.0.0 validate
> node scripts/validate-data.mjs

PASS counts: internships=54 companies=24 crawl_runs=15 link_checks=54 source_records=108
PASS missing_null_counts: stipend_min=11 stipend_max=11 currency=11 duration_months=16 deadline=19 experience=22
validation passed: 0 issues

> internship-intelligence-frontend@1.0.0 build
> vite build

vite v8.3.8 building client environment for production...
transforming...
53 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   1.93 kB │ gzip:  0.79 kB
dist/assets/index-BIvkXmkR.css   41.56 kB │ gzip:  8.32 kB
dist/assets/index-CmwZ9AWC.js   319.34 kB │ gzip: 94.64 kB

✓ built in 204ms
BUILD_EXIT=0
```

```text
$ npm run check:paths

PASS relative-imports: checked 41 code files
PASS unsafe-paths: checked 44 source files
PASS root-assets: checked root-relative src/href/url references
PASS vite-base: confirmed no hardcoded base
check:paths passed
PATHS_EXIT=0
```

## Remaining known diagnostic notices

No category target failed. Lighthouse still reports non-blocking diagnostics that do not affect the four category scores:
- `unused-javascript` score 0.5.
- `network-dependency-tree-insight` score 0.
- `render-blocking-insight` score 0 for the Google Fonts stylesheet.
- `llms-txt` and `ard-schema` advisory audits score 0.

These were not changed because doing so would require new assets/dependencies or a visual/loading redesign outside the approved scope.

## Evidence logs

- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase1-npm-ci.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase1-build.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase1-preview.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase1-deps.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase1-config.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase2-check-paths.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase3-config.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase5-verify.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase6-final3.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase6-states.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase7-lighthouse-check.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\phase7-final.log`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\lighthouse-mobile-final.json`
- `C:\Users\karti\AppData\Local\Temp\opencode\release-logs\lighthouse-desktop-final.json`
