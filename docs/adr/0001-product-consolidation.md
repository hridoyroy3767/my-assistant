# ADR-0001 — Product consolidation (provisional)

| Field | Value |
|---|---|
| **ID** | ADR-0001 |
| **Status** | **DRAFT — PROPOSED / provisional. NOT Accepted, NOT final.** It may only be marked Accepted after (a) owner approval of this text, (b) the Windows installer gate in §3.1 passes, and (c) the pre-push privacy gate in D6 is cleared. |
| **Date** | 2026-12-21 |
| **Branch / base** | `arena/c7dc0eb8-my-assistant` / `689a6f2` |
| **Deciders** | Repository owner (all decisions in §3 are owner decisions; this document only records them) |
| **Author** | Read-only review (no code, README or config was changed to produce this ADR) |
| **Scope of this ADR** | Which product this repository ships, what happens to the other one, voice posture, repository visibility, secret-handling policy |
| **Out of scope** | Any deletion, any code/config/README change, license choice, history rewrite, CI setup |
| **Related** | `docs/REMEDIATION_ROADMAP.md` (R-01, R-02, R-03, R-06, R-10…R-13, R-30…R-33) |

### Status vocabulary used below

| Tag | Meaning |
|---|---|
| `VERIFIED-HERE` | I reproduced/observed it in this Linux sandbox; the command is in §6 |
| `STATIC` | Read from the file cited; no runtime proof needed |
| `NOT-VERIFIED` | Cannot be proven here (needs Windows, Electron binary, real mic, or the owner's intent) |
| `PROVISIONAL` | Owner-level decision recorded but **not yet final** |

---

## 1. Context

This repository contains two complete, independently-designed products plus a third set of documents that describes an older one.

1. **Gen 1** — Electron shell `electron/`, renderer `src/`, Python agent `backend/stonic_agent/` exposing the `/v1/*` + `/v1/events` contract. Every build and packaging script in the repository targets this tree.
2. **V3** — Electron shell `desktop/`, renderer `ui/`, Python service `stonic/` exposing `/api/*`. No script builds its renderer and no packaging script installs it coherently.
3. **Legacy V2 documents** — root-level README text, `requirements.txt`, `frontend/`, `models/`, Inno Setup, `stonic-v2==0.2.0`, none of which exist in the tree.

Because the documentation contradicts the code in several places (§5), the repository owner cannot rely on the docs to answer "which product is this?". This ADR exists to answer that once, with evidence, before any repair work starts. It intentionally withholds a final verdict until the installer is inspected on Windows.

---

## 2. Decision summary (all provisional)

| ID | Provisional decision | Status | Confidence |
|---|---|---|---|
| **D1** | **Gen 1 is the primary candidate** for the shipped product. | `PROVISIONAL` — becomes final only after §3.1 gate | High (installer evidence is one-directional) |
| **D2** | **V3 is preserved, not deleted.** It is documented as "present in the repository, not installable today". | `PROVISIONAL` | High |
| **D3** | **Voice is experimental and off by default.** No launch-ready claim without real Windows mic/speaker testing. | `PROVISIONAL` (current code disagrees — `backend/stonic_agent/config.py:16-17`) | High on intent, code not yet aligned |
| **D4** | **The repository stays private.** | `PROVISIONAL` | High |
| **D5** | **Real API keys are never committed.** `.env` is local-development only and gitignored; production uses Settings/OS secret storage or environment variables. | `PROVISIONAL` (policy sound; enforcement incomplete — §3.5) | High on intent, gaps listed |
| **D6** | **Pre-push privacy gate (BLOCKING).** `backend/Desktop/screen_capture.png`, `downloads_path.txt` and `scripts/validate_windows_report.json` must be reviewed for personal data before **anything** is pushed. Until the review **and** the owner's verdict are recorded, these files may not be pushed. | `PROVISIONAL` — gate in force; verdict recorded 2026-12-21 (§8), which is **not** a push authorisation | Blocking by owner instruction |

---

## 3. Decisions in detail

### D1 — Gen 1 is the primary candidate (PROVISIONAL)

**Decision (provisional):** treat the Gen 1 tree (`electron/` + `src/` + `backend/stonic_agent/`) as the product the Windows installer builds, until the gate below is executed on Windows and fails.

**Why (evidence, not opinion):**

| # | Claim | Evidence | Status |
|---|---|---|---|
| E1 | The package identifies itself as Gen 1, version 1.0.0 | `package.json:4` `"version": "1.0.0"`; `package.json:45` `"appId": "ai.stonic.gen1"`; `package.json:5` description begins "STONIC Gen 1" | `STATIC` |
| E2 | The Electron entry is the Gen 1 shell | `package.json:6` `"main": "dist-electron/main.js"`; produced only from `electron/main.ts` by `scripts/build-electron.mjs:4-7` | `STATIC` |
| E3 | electron-builder packages only Gen 1 artefacts | `package.json:51-55` `files: ["dist/**","dist-electron/**","package.json"]` — `ui/**`, `desktop/**`, `stonic/**` are absent | `STATIC` |
| E4 | The packaged agent binary is the Gen 1 backend | `package.json:17` PyInstaller entry `backend/run_agent.py` → `backend/stonic_agent/__main__.py` → `backend/stonic_agent/app.py:create_app`; `package.json:56-60` `extraResources: dist-agent/stonic-agent → agent`; consumed at `electron/main.ts:44` (`resourcesPath/agent/stonic-agent.exe`) | `STATIC` |
| E5 | That backend exposes the contract the Gen 1 renderer speaks | `backend/stonic_agent/app.py:480` `mount_gen1(app, core, auth, token)` → `/v1/*`; consumed by `src/lib/api.ts` via `electron/preload.ts` | `STATIC` |
| E6 | The built renderer is Gen 1, not V3 | Built `dist/assets/*.js` contains `SYSTEM STANDBY` (`src/components/dashboard.tsx:50`) and `STOP AI` (`:61`) but **not** `LOCAL WORKSPACE` (`ui/App.tsx:186`) or `CONNECT AI` (`ui/App.tsx:75`) | `VERIFIED-HERE` (after `npm run build`) |
| E7 | The renderer loads that build | `electron/main.ts:126` `win.loadFile(dist/index.html)`; `vite.config.ts` builds root `index.html` → `src/main.tsx` | `STATIC` |
| E8 | Version numbers agree on the Gen 1 side | `backend/stonic_agent/__init__.py` `__version__ = "1.0.0"` = `package.json:4` | `STATIC` |
| E9 | The installer script follows exactly this chain | `scripts/build-windows-installer.ps1:29` `backend\requirements-windows.txt`; `:43` `npm run build:renderer`; `:45` `npm run build:electron`; `:50` PyInstaller `backend\run_agent.py`; `:55` `electron-builder --win nsis` | `STATIC` |
| E10 | No packaging script in the installer path touches V3 | grep for `stonic.app`, `desktop/main.cjs`, `ui/` across `package.json` + `scripts/build-windows-installer.ps1` + `scripts/build-electron.mjs` → 0 hits | `VERIFIED-HERE` (grep) |
| E11 | V3's own Python version/name contradicts Gen 1 | `pyproject.toml:6-9` `stonic-v3` / `0.3.0` / `>=3.12,<3.13`; `stonic/app/api.py:102` FastAPI title "STONIC V2", version "0.2.0" | `STATIC` |
| E12 | The third packager is self-contradictory, which is *why* V3 must not be assumed shippable | `scripts/package-windows.py:848` copies `desktop/main.cjs` (V3 shell), `:1164` imports `stonic.app.api` (V3 backend), but `:198` requires `ROOT/dist/index.html` — the Gen 1 renderer, and `ui/` is never built | `STATIC` |

**What this decision does NOT say:** it does not say V3 is worthless, and it does not authorise deleting anything.

#### 3.1 Verification gate — the only thing that can make D1 final

| Step | Action | Platform | Pass condition |
|---|---|---|---|
| G1 | `npm ci && npm run build && npm run agent:freeze && npx electron-builder --win nsis` | Windows 11 x64 | installer produced in `release/` without manual intervention |
| G2 | Inspect `release/win-unpacked/resources/` | Windows | `agent/stonic-agent.exe` exists; `app.asar` contains `dist/` and `dist-electron/`; **no** `ui/`, `desktop/` or `stonic/` |
| G3 | Install on a clean Windows user account, launch, open Settings → Providers | Windows | window appears, agent state reaches `ready`, a provider connection test runs `NOT-VERIFIED` today |
| G4 | Launch **and** uninstall, confirm user data behaviour | Windows | app data under `%LOCALAPPDATA%\Stonic AI` survives uninstall (`package.json:79-83` `deleteAppDataOnUninstall: false`) |

If G1–G2 pass → this ADR may be marked **Accepted** for D1. If they fail → D1 is withdrawn and D2's status is revisited before any other work.

### D2 — V3 is preserved, not deleted (PROVISIONAL)

**Decision (provisional):** V3 source stays in the repository. Repair work does not delete, move or "archive-out" `ui/`, `stonic/`, `desktop/`, `scripts/runtime.cjs`, `scripts/package-windows.py`, `tests/e2e/` or `playwright.config.ts`. Any future change to them requires its own ADR.

**Consequences:**
- Contributors will still see code that cannot run; documentation must say so explicitly (planned README §1, §11 — not yet written).
- `docs/REMEDIATION_ROADMAP.md` R-02 currently says "remove from main"; that text must be amended to "preserve + document as non-installable" (pending owner approval, tracked as C0-5).
- Two test suites and two Python version expectations remain in tree (`pyproject.toml:9` demands 3.12; the Gen 1 backend runs on 3.11 — `VERIFIED-HERE`).

**Reversal trigger:** owner decides V3 is the real product → this ADR is superseded, and D1's evidence table is reused in reverse.

### D3 — Voice is experimental, default off (PROVISIONAL)

**Decision (provisional):** voice ships as an experimental capability that is **disabled by default**, and no "launch-ready" claim is made until microphone, speaker and Gemini Live are exercised on real Windows hardware.

**Why:**
- Current code contradicts the intent: `backend/stonic_agent/config.py:16` `"voice_enabled": True`, `:17` `"tts_enabled": True` `STATIC`.
- `backend/stonic_agent/config.py:49` `"start_agent_on_launch": False` and `stonic/config/settings.py:62,64` (`voice_cloud_consent=False`, `voice_autostart=False`) already follow the "off by default" principle `STATIC`.
- Real audio was never verified: `BUILD_REPORT.md` §"NOT verified" explicitly lists *"Real microphone / speakers (no audio hardware here)"* `STATIC`.
- Documentation disagrees with itself: `Setup-Stonic.cmd:10-22` deletes "retired" voice artefacts while `backend/stonic_agent/voice_live.py`, `stonic/voicelive/` and `docs/VOICE.md` ship `STATIC`.
- Privacy consequence: enabling voice streams microphone audio to Google, so default-off is also the privacy-safe default (`stonic/config/settings.py:62` help text; `PRIVACY.md`) `STATIC`.

**Proposed follow-up (NOT done, needs separate approval):** flip `config.py:16-17` to `False`, label voice "Experimental" in the UI, and state the posture in the README.

**Reversal trigger:** a documented Windows test session (mic → Gemini Live → tool call → spoken reply, plus mute/stop/barge-in) recorded in `docs/`.

### D4 — Repository stays private (PROVISIONAL)

**Decision (provisional):** private history is the working assumption, so a history rewrite is not required for the hygiene items already identified.

**Why:** committed personal artefacts exist and are recoverable from a single squashed commit `689a6f2` — e.g. `backend/Desktop/screen_capture.png` (full desktop screenshot of the author's machine), `downloads_path.txt`, `scripts/validate_windows_report.json` `STATIC`. If the repository ever goes public, the rewrite/rotation decision must be taken **before** the first push, not after.

**Verified remote state (2026-12-21) `VERIFIED-HERE`:** `gh repo view hridoyroy3767/my-assistant --json isPrivate` → `{"isPrivate": true, "defaultBranchRef": {"name": "main"}}`; `git rev-parse origin/main` → `689a6f2`, identical to this branch's base and to `HEAD` (`git rev-list --left-right --count origin/main...HEAD` → `0 0`). Consequence: the personal artefacts listed above are **already present on the private remote**, so this ADR cannot claim to have prevented publication — containment is governed by D6 below.

**Reversal trigger:** owner decides to publish → new ADR covering history rewrite + secret rotation + license.

### D5 — Secret handling policy (PROVISIONAL)

**Decision (provisional):**
1. A real API key is never committed, in any file, in any branch.
2. `.env` is local development only and must stay gitignored.
3. Production/daily use takes keys from Settings (OS secret storage) or environment variables.

**Current state — limited strictly to what the scans in §6.1 actually covered (no broader claim):**
- `.gitignore:7` `.env`, `:8` `.env.*`, `:9` `!.env.example` → `git check-ignore -v .env` returns `.gitignore:7`; the only tracked env file is `.env.example` `VERIFIED-HERE`.
- **No credential was found by the scans listed in §6.1.** That is an observation about those specific scans, **not proof of absence**: they are regex-based, they do not inspect binary files, they do not inspect git history/objects, and no entropy scanner (gitleaks, trufflehog) was run. Every hit they produced is an obviously fake test value — `backend/tests/test_gen1_api.py:278`, `tests/test_voicelive_api.py:10`, `tests/test_voicelive_scripts.py:56`, `tests/test_voicelive_service.py:474-475` `VERIFIED-HERE` (commands in §6.1).
- A saved key is masked in the API response and never written to disk when no OS keyring exists — observed live: `PUT /v1/secrets/geminiLive` returned `stored_in: "memory_only"`, and a grep of the data directory found no plaintext key.

**Gaps this ADR records but does not fix:**
| Gap | Evidence | Consequence |
|---|---|---|
| `.env` is ignored but **never read** by any code (no dotenv loader) | grep for `dotenv`/`load_dotenv` across the repo → 0 hits; `README.md:321` still instructs `AI_API_KEY` in `.env` | A developer who follows the README gets no configuration at all |
| Secret storage silently degrades to memory-only | `backend/stonic_agent/config.py:86-113`; installed `keyring` is absent from `pyproject.toml`, so the `Setup-Stonic.cmd:24` (`uv sync`) path does not install it | Keys appear "saved" but vanish on restart; `PRIVACY.md` claims Windows Credential Manager |
| Three different secret stores exist | `backend/stonic_agent/config.py` (keyring), `stonic/security/secrets.py` (DPAPI file), `stonic/app/api.py` vs Gen 1 `/v1/secrets/*` | Docs cannot be correct for all of them at once |
| No secret scanning in the repo | no `.github/`, no gitleaks/pre-commit config | Nothing prevents the next accidental commit |

**Reversal trigger:** none expected; this is a standing policy.

### D6 — Pre-push privacy gate (PROVISIONAL, BLOCKING — owner directive 2026-12-21)

**Decision (provisional, in force immediately):** the three files below must be reviewed for personal data **before they are pushed anywhere**. Until that review is completed **and the owner's verdict is recorded in §8** they may not be pushed; and even then a push needs its own explicit permission (§8 and R1) — a privacy verdict never authorises a push.

**Current state of the gate `VERIFIED-HERE`:** the review of the three files is **complete** and the owner's verdict is **recorded in §8 (2026-12-21)**. The gate stays **closed for push/visibility/distribution** — the verdict is a privacy decision, not a push authorisation. It is also partly overtaken by history — `origin/main` already equals `689a6f2`, and `git cat-file -e origin/main:<path>` succeeds for all three files, so they are already on the private remote. The gate therefore binds as follows:

| # | Rule | Status |
|---|---|---|
| R1 | No push of any commit from this branch without explicit separate permission. The §8 verdict does **not** authorise a push (nothing of this review has been pushed: `HEAD` == `origin/main`, ahead/behind `0 0`) | In force |
| R2 | No change to repository visibility, and no share/transfer of the repository, without explicit separate permission — the repository stays private | In force |
| R3 | No distribution of these files (release artefact, docs bundle, screenshot set, support attachment). P1's recorded verdict forbids any use in public documentation, releases or artefacts | In force |
| R4 | The three files stay in the working tree, unmodified (D2 — nothing is deleted) | In force |
| R5 | Containment route for the artefacts that stay on the private remote: (a) stay private and accept, (b) history rewrite + force-push coordination, or (c) repository replacement | **Unresolved** — the verdict accepts the current private state; no route for a future public release is chosen yet |

**Files under the gate**

| # | Path | Personal-data classes present (sanitised — no captured content is reproduced here) | Review status |
|---|---|---|---|
| P1 | `backend/Desktop/screen_capture.png` | Real (non-synthetic) Windows desktop session: capture time and date, taskbar/tray app inventory, keyboard-locale hint, a weather tile, browser window titles, and in-app chat/log text from the owner's own session. **No** names, e-mail, account/avatar, IP, credential or token were **observed in the inspected regions**. Coverage limit: the whole frame was viewed at native size and four regions at 2x zoom, but **no OCR was run** — small, blurred or low-contrast text, and any content inside surfaces not rendered in this capture, could not be read. Embedded PNG metadata: none (no EXIF, no text chunks) | reviewed; verdict recorded 2026-12-21 (§8) |
| P2 | `downloads_path.txt` | A single-line Windows user-profile path containing the owner's profile name. Referenced by no code (`grep` → 0 hits) | reviewed; verdict recorded 2026-12-21 (§8) |
| P3 | `scripts/validate_windows_report.json` | Machine-fingerprint values only: OS platform/build string, installed-application count, audio-device count, elevation status. Regex search for paths, e-mail, IPv4, usernames and serials returned **0 hits**; the whole JSON was read as text and no key material was observed (the only key-related content is a statement that no key was present) | reviewed; verdict recorded 2026-12-21 (§8) |

### D6 review result — sanitised summary (2026-12-21)

**Method:** file size + reference search + PNG metadata extraction + visual inspection of four zoomed regions of the image + full read and regex scan of the JSON. No OCR was available. **By owner instruction, this ADR deliberately does not copy any chat text, user-profile name, timestamp, count or hash from the reviewed files**; the evidence stays in the review session, and only data *classes* are recorded here.

| # | Direct identifiers | Quasi-identifiers | Risk | Recommendation |
|---|---|---|---|---|
| P1 | none found | yes — real-session capture time, locale hint, installed-app profile, visible in-app conversation | **Medium** | **NEVER PUBLISH.** It is referenced by no code or doc, is functionally redundant, and a synthetic equivalent already exists in `docs/screens/` |
| P2 | a user-profile name | links to the maintainer identity already published in `README.md` | **Medium-Low alone / Medium when combined** | **DO NOT PUBLISH.** It is dead weight with zero functional value |
| P3 | none | yes — machine fingerprint numbers only | **Low** | **May stay in the private repository.** If ever published, review and redact the platform/build string, the counts and the elevation status first |

**Combination note:** taken together, P1 + P2 + P3 describe one identifiable person's machine session (identity + session + fingerprint). **No credential material was observed** in the inspected content of the three files. That is an observation about this limited inspection, **not** a clean result: no OCR was run on the image, and no automated binary, entropy or history-level scan of these three files was performed (limits are listed in §6.1).

**What is still required from the owner (not done here):**
1. ~~Record a verdict per file in the §8 sign-off table.~~ **Done 2026-12-21** — see §8 (the owner recorded the verdict on the basis of this read-only report, without inspecting the files directly).
2. If any verdict is *never publish / do not publish*, decide the containment route under R5 before the next push.
3. P3's publish-time redaction is a decision for whoever prepares the public release, not for this ADR.

**Scope discipline:** D6 constrains *future push/publish actions only*. It deletes, edits and moves nothing, and it is not a code change.

**Blocks:** C0-2 (README rewrite) may be drafted locally **only with separate owner approval**, and nothing from this branch is pushed until separate push permission is granted (D6-R1).

---

## 4. Consequences of accepting this ADR as a whole

1. Repair work is ordered around **one** installable product, without destroying the other (`docs/REMEDIATION_ROADMAP.md` Phases 1→6).
2. Documentation must state the split explicitly — "Gen 1 ships, V3 is preserved but not installable" — instead of describing a third, non-existent product.
3. Any voice claim in a release note must be marked experimental until a Windows audio test is recorded.
4. Any change that would delete an `ui/`, `stonic/` or `desktop/` file needs its own ADR.
5. Secret policy becomes reviewable: a PR containing a real key is rejected regardless of branch (enforcement mechanism still to be added — R-32).
6. **Nothing from this branch is pushed without separate permission (D6-R1)**; the three personal artefacts remain in place and are already present on the private remote, and a containment route (D6-R5) is still unresolved for any future public release.

---

## 5. Appendix B — documentation/reality contradictions this ADR relies on

Recorded because D1 and D2 depend on "the docs are not a trustworthy source today".

| Doc claim | Path | Reality |
|---|---|---|
| Unresolved merge conflict, two different READMEs in one file | `README.md:1`, `:932`, `:981` | file is not a coherent document `VERIFIED-HERE` |
| `pip install -r requirements.txt` (repository root) | `README.md:287`, tree at `:219` | no root `requirements.txt`; real files are `backend/requirements*.txt` |
| `AI_API_KEY` in `.env` | `README.md:321` | no code reads `.env` or that variable `VERIFIED-HERE` |
| Release `Stonic-V2-0.2.0-win-x64`, Inno Setup | `README.md:484`, `:500` | actual target is NSIS via electron-builder (`package.json:74-75`) |
| `npm run test:ui` | `docs/BUILD_STATUS.md:32` | no such npm script `STATIC` |
| Voice retired / voice ships | `Setup-Stonic.cmd:10-22` vs `docs/VOICE.md` | both are in the tree `STATIC` |
| Setup path installs everything needed | `Setup-Stonic.cmd:24-28` + `Start-Stonic.cmd:4` | `uv sync` installs no `keyring`/`pywinauto`; Electron spawns plain `python` because `STONIC_PYTHON` is never set (`electron/main.ts:45`) `STATIC` |
| `backend/requirements-dev.txt` | `scripts/setup-windows.ps1:4` | file does not exist `VERIFIED-HERE` (ls) |

---

## 6. Verification log (what was run to write this ADR)

| Command | Result |
|---|---|
| `npm ci --ignore-scripts && npm run build` | renderer + Electron bundle produced `VERIFIED-HERE` |
| grep built `dist/assets/*.js` for Gen 1 vs V3 strings | Gen 1 strings present, V3 strings absent `VERIFIED-HERE` |
| `npx tsc --noEmit -p tsconfig.json` + `electron/tsconfig.json` | clean `VERIFIED-HERE` |
| `python -m pytest tests/test_gen1_api.py -q` (cwd `backend`) | 17 passed `VERIFIED-HERE` |
| `python tests/legacy_backend_suite.py` | 27/27 passed `VERIFIED-HERE` |
| live `python -m stonic_agent` + curl `/health`, `/v1/settings` | token required (401 without), secret masked, `secret_protection: memory-only` on Linux `VERIFIED-HERE` |
| `git check-ignore -v .env` | `.gitignore:7` `VERIFIED-HERE` |
| PyPI/registry checks, `npm audit`, `npm outdated` | `electron` 33.4.11 (latest 45.8.2); audit 5 critical / 13 high `VERIFIED-HERE` |
| `git remote -v`; `git rev-parse origin/main`; `git rev-list --left-right --count origin/main...HEAD`; `git cat-file -e origin/main:<path>` ×3; `gh repo view --json isPrivate` | origin = private GitHub repo; `origin/main` = `689a6f2` = `HEAD` (`0 0`); all three gated files present on `origin/main` `VERIFIED-HERE` |
| `detect-secrets scan --all-files` (details in §6.1) | 5 findings in 5 files, each inspected and benign `VERIFIED-HERE` |
| **Not possible here** | Windows installer build/inspect (G1–G4), real microphone/speaker/Gemini Live, PortAudio, Python 3.12 binary, Electron runtime, and the owner's verdict on the three gated files (the review is recorded in D6; sign-off is pending) |

### 6.1 Secret scans actually run — and what they cannot prove

The claim this ADR supports is narrow: **"the scans below were run, and none of them found a live credential."** It is **not** "there is no key anywhere in this repository."

| # | Scan | How it was run | Result | What it cannot cover |
|---|---|---|---|---|
| S1 | Known key-format regex (`sk-…`, `AIza…`, `ghp_…`, `xox[baprs]-…`, `-----BEGIN … PRIVATE KEY`, `tvly-…`) across text files, excluding `node_modules/`, `.git/`, `dist*/` | `grep -rInE` | 0 live hits; 5 hits, all fake fixtures: `backend/tests/test_gen1_api.py:278`, `tests/test_voicelive_api.py:10`, `tests/test_voicelive_scripts.py:56`, `tests/test_voicelive_service.py:474-475` | binaries, archives, base64-embedded values, renamed formats |
| S2 | Assignment regex — `api_key|token|secret|password` immediately followed by a ≥12-character string literal | `grep -rInE` | 0 hits | secrets split across lines or built by concatenation |
| S3 | Environment-file inventory | `git check-ignore -v .env`; `git ls-files \| grep -i env` | `.env` and `.env.*` ignored (`.gitignore:7-8`); only `.env.example` tracked | untracked scratch files outside git's view |
| S4 | Runtime disk check — save a key through `PUT /v1/secrets/geminiLive`, then search the data directory | live agent + `grep -rl <value>` | response `stored_in: "memory_only"`; value absent from disk | platforms where an OS keyring *does* persist (keys legitimately stored there) |
| S5 | Entropy/regex scanner | `detect-secrets scan --all-files` (PyPI package, run 2026-12-21) | 5 findings, all inspected and benign: `backend/tests/test_gen1_api.py:13` (`SECRET = "nvapi-FAKEKEYFORTESTS123456"`), `tests/test_foundation.py:127` and `tests/test_web_research.py:33` (deliberately malformed `user:pw@` / `key:secret@` URLs used as rejection fixtures), `docs/REMEDIATION_ROADMAP.md:104` (prose describing the secret-storage gap), `.pytest_cache/CACHEDIR.TAG` (generated, gitignored) | PNG/binary pixel content, git history objects, `.zip`/artefact payloads |
| S6 | Remote-state check | `git rev-parse origin/main`; `git cat-file -e origin/main:<file>`; `gh repo view --json isPrivate` | private repo; the three gated files are already on `origin/main` | the owner's sign-off on those files — the review itself is recorded in D6 |

**Not run, and therefore not claimed:** `gitleaks`, `trufflehog`, any binary/EXIF/PNG-text-chunk inspection, any scan of git objects or deleted blobs, any scan of release artefacts or model files.

**Coverage of the three D6-gated files (explicit):** P3 was read in full as text and regex-scanned; P2 was read in full (a single short text line); P1 was inspected **visually only** — native size plus four regions at 2x zoom, **no OCR** — so unreadable or blurred text inside the image is an acknowledged blind spot. None of the three was examined by an entropy/binary scanner, an image-content or metadata carver beyond what Pillow reported, or a history-level object inspection. Until one of these is run, no document in this repository — including `PRIVACY.md` — may state that the repository is "free of secrets".

---

## 7. Open questions for the owner

1. After G1–G2 on Windows pass, is D1 promoted to **Accepted**, or does V3 remain a candidate for the next major version?
2. Should `.env` become genuinely readable in local development (add a loader), or should the README document environment variables only? (roadmap R-06)
3. Is voice on the critical path for the next release, or explicitly "post-1.0 experimental"? (D3)
4. When V3 work resumes, is the target a separate repository/branch, or this one? (affects D2's documentation wording)

---

## 8. Change log

| Date | Change | By |
|---|---|---|
| 2026-12-21 | Draft created as **Proposed (provisional)**. No code, README or config changed; nothing committed. | review pass |
| 2026-12-21 | Owner verdict recorded in §8 for the three gated files (P1 never in public docs/releases/artefacts; P2 never in a public release, working-tree removal deferred to a separately approved cleanup; P3 may stay private, redact before public). `Decision by` = repository owner on the basis of the read-only review report; the review-method column notes that no OCR was run on P1; date 2026-12-21. An explicit note states the sign-off authorises no deletion, history rewrite, commit or push. Gate rules R1/R2 reworded accordingly; R5 recorded as unresolved for a future public release. | review pass |
| 2026-12-21 | Narrowed the credential wording at owner request: the ADR now states that no credential was **observed in the inspected regions**, and explicitly records that no OCR was run and no automated binary/entropy/history scan covered these three files (§6.1). No file was deleted or edited, no history rewrite, no push, no visibility change. | review pass |
| 2026-12-21 | Privacy review (read-only) of the three gated files added to D6 as a **sanitised** summary: data classes and recommendations only, no chat text, profile name, timestamp or hash reproduced; P1 row rewritten to remove the previously captured specifics. Review status at that moment was "review completed; owner verdict pending". (Superseded later the same day: the verdict is now recorded in §8.) No file was deleted or edited, no `.gitignore` change, no history rewrite, no commit, no push. | review pass |
| 2026-12-21 | Owner accepted the draft **as a draft only** — status stays `PROPOSED / provisional`, never `Accepted`. Added **D6 pre-push privacy gate** (blocking) for `backend/Desktop/screen_capture.png`, `downloads_path.txt`, `scripts/validate_windows_report.json`. Narrowed the secret claim to "no credential found by the scans in §6.1" and listed those scans plus their blind spots. Recorded that the three gated files are already on the private `origin/main`. Still no deletion, code change, commit or push. | review pass |

### Owner sign-off (verdict recorded 2026-12-21)

| File | Verdict | Decision by | Review method | Date |
|---|---|---|---|---|
| `backend/Desktop/screen_capture.png` | **Never used in public documentation, releases or artefacts.** It is currently present only in the private remote history | repository owner (on the basis of the read-only review report) | AI-assisted read-only inspection; **no OCR was run on P1** | 2026-12-21 |
| `downloads_path.txt` | **Not in any public release.** Removal from the working tree is a separate cleanup and requires its own permission. It is currently present only in the private remote history | repository owner (on the basis of the read-only review report) | AI-assisted read-only inspection; **no OCR was run on P1** | 2026-12-21 |
| `scripts/validate_windows_report.json` | **May stay in the private repository.** It must be reviewed and redacted before any public release | repository owner (on the basis of the read-only review report) | AI-assisted read-only inspection; **no OCR was run on P1** | 2026-12-21 |

> **This sign-off is a privacy decision only.** It is **not** permission to delete or move any file,
> **not** permission for a history rewrite, **not** permission to commit, and **not** permission to
> push or to change repository visibility. Each of those still requires explicit, separate approval.
> The reviewer column records a method, not a person; the owner did not inspect the three files directly.
