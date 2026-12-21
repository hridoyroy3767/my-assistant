# STONIC — Remediation Roadmap

**Created:** 2026-12-21 · **Branch:** `arena/c7dc0eb8-my-assistant` (base `689a6f2`)
**Source of findings:** full read-only review of this checkout (structure, README/setup, security, dependencies, tests, build/run).
**Status of this document:** plan only. No code change is implied by a line in this file until its phase is approved.

---

## 0. Baseline snapshot (measured, not assumed)

These numbers are the "before" values the roadmap must improve. All were produced in a Linux sandbox with a fresh `venv` and `npm ci --ignore-scripts`.

| Signal | Baseline | Target |
|---|---|---|
| `npm run typecheck` | clean | stays clean (CI gate) |
| `npm run build` | success | stays green (CI gate) |
| `npx vitest run` | 3/3 pass | ≥ 3, plus UI logic tests for any new panel |
| `backend/tests/test_gen1_api.py` | 17/17 pass | stays green (CI gate) |
| `backend/tests/legacy_backend_suite.py` | 27/27 pass | stays green (CI gate) |
| Root `pytest` (V3 suite) | **collection fails on Python 3.11**; 323 pass / 29 fail (PortAudio) / 2 skip in a patched 3.11 copy on 3.12-only syntax | runs green on the declared Python 3.12 in CI |
| `npx playwright test` | **cannot run** (wrong webServer, missing dependency, specs target an unbuilt UI) | replaced or removed |
| `npm audit` | 5 critical, 13 high, 7 moderate, 2 low | 0 critical/high in runtime deps, 0 critical anywhere |
| `electron` | 33.4.11 (latest 45.8.2, EOL) | current supported major |
| Unresolved merge conflicts | 1 file (`README.md`, lines 1 / 932 / 981) | 0 |
| Dead/duplicate product trees | 2 (Gen 1 + V3) | 1 |
| `LICENSE`, `.github/`, CI, linter config, `SECURITY.md` | none | all present |
| Documented setup path that actually works end-to-end | **unknown / broken** | verified on a clean Windows 11 account |
| Personal data committed | 4 artifacts | 0 |

### Facts that drive the whole plan

1. **Two products live in one repo.**
   - *Gen 1 (shipped by every npm/ps1 script):* `electron/main.ts` + `src/` + `backend/stonic_agent` (contract `/v1/*`, `/v1/events`). Entry: `package.json:7` → `dist-electron/main.js`.
   - *V3 (`stonic` 0.3.0):* `desktop/main.cjs` + `ui/` + `stonic/` (contract `/api/*`). No npm script launches it; `ui/` is never built by `vite.config.ts`; `desktop/main.cjs` loads the Gen 1 bundle that `stonic/app/api.py:627` mounts.
2. **The documentation describes a third, older product**: root `requirements.txt`, `frontend/`, `models/`, Inno Setup, `stonic-v2==0.2.0` (`README.md:214-250, 293, 520-545`).
3. **Setup scripts disagree with each other** (`Setup-Stonic.cmd` vs `scripts/setup-windows.ps1` vs `scripts/build-windows-installer.ps1` vs `scripts/package-windows.py`): different Python versions, different dependency files, different installers, and at least one references a file that does not exist.
4. **Security posture is good in architecture and uneven in enforcement**: auth/CSP/IPC/redaction are solid, but (a) the confirmation gate trusts the model's own `sensitive` flag, and (b) secret persistence silently degrades depending on how the app was installed.

---

## 1. How to use this roadmap

- Work top-down by phase. Phases 0→2 are **blocking**; do not start feature work before them.
- Every task has: **ID · evidence · action · acceptance test · effort · blocks**.
- "Acceptance test" is a command or a one-line manual check — not an opinion.
- A phase is done only when *all* its acceptance tests pass **and** the release checklist in §9 still passes.
- IDs are stable; use them in commit messages and PR titles (e.g. `fix(sec): R-10 tool-declared confirmation gate`).

Effort unit = **1 day of one experienced developer**. Totals are sequencing estimates, not promises.

---

## 2. Phase 0 — Decision gate (0.5 day, blocking)

**Goal:** one product, one architecture, one story. Everything else becomes cheaper.

| ID | Decision | Recommended option | Why |
|---|---|---|---|
| R-01 | Which product ships? | **Gen 1** | It is what `npm start`, `npm run dist` and `build-windows-installer.ps1` already build; it has a passing contract suite (17) + behaviour suite (27) + a real Electron e2e harness (`scripts/e2e-main.cjs`, 38 checks, `docs/screens/e2e-results.json`). |
| R-02 | What happens to V3 (`stonic/`, `ui/`, `desktop/`, `scripts/runtime.cjs`, `scripts/package-windows.py`, `tests/e2e/*.spec.ts`)? | Preserve on a `v3-archive` tag/branch, remove from `main` | Keeping it invites contributors to fix code that cannot run and doubles every future doc/CI change. If V3 is the real target instead, invert the plan and archive Gen 1 — but do it **once**, explicitly. |
| R-03 | Is voice in scope for the next release? | **Yes** (ships today: `backend/stonic_agent/voice_live.py`, `docs/VOICE.md`) | `Setup-Stonic.cmd:10-22` currently deletes voice leftovers while the repo ships voice — pick one truth. |

**Acceptance:** a short ADR (`docs/adr/0001-product-consolidation.md`) recording the three answers, merged before any code phase.

**If R-01 = Gen 1, immediately downstream deletions:** `ui/`, `desktop/`, `stonic/`, `tests/` (V3 pytest suite), `tests/e2e/`, `playwright.config.ts`, `scripts/runtime.cjs`, `scripts/package-windows.py`, `scripts/validate_windows.py`, `docs/V3_*.md`, `docs/MASTER_SPEC_REFERENCE.md`, `docs/ARCHITECTURE.md` (rewrite), `pyproject.toml`/`uv.lock` (replace with `backend/`-scoped packaging), `.env.example` (rewrite).
**If R-01 = V3, downstream deletions are the mirror image** — and R-06 becomes a prerequisite rather than a cleanup.

---

## 3. Phase 1 — Trust & documentation (2 days, blocking)

**Goal:** a stranger can clone, install, run, and trust what they read.

| ID | Evidence | Action | Acceptance | Effort |
|---|---|---|---|---|
| R-04 | `README.md` lines 1 / 932 / 981 hold `<<<<<<< HEAD`, `=======`, `>>>>>>>` — two whole READMEs concatenated | Delete the lower half; rebuild one README from verified facts | `grep -rE '^(<<<<<<<|=======|>>>>>>>)' README.md` returns nothing | 0.5 |
| R-05 | README install path is fictional: `pip install -r requirements.txt` (`README.md:293`), `frontend/`, `models/`, `release\Stonic-V2-0.2.0` (`README.md:214-250, 520-545`), Inno Setup | Rewrite "Getting Started" to the one path proven in Phase 3; delete every directory tree that does not exist | A new contributor follows the README on clean Windows and reaches a running window with zero undocumented steps | 1.0 |
| R-06 | **No `.env` loader anywhere** (no `python-dotenv`, no `dotenv` import) yet `README.md:325-340` instructs creating `.env` with `AI_API_KEY`, which no code reads. Real names: `STONIC_PROVIDER_API_KEY`, `STONIC_GEMINI_API_KEY`, `STONIC_SEARCH_API_KEY` (`backend/stonic_agent/config.py:81`), `STONIC_TOKEN`, `STONIC_DATA_ROOT`, `STONIC_PORT`, `STONIC_PYTHON` | Decide: support `.env` (add `python-dotenv` + load in `backend/stonic_agent/__main__.py`) **or** document env vars only. Then rewrite `.env.example` with every variable actually read | `.env.example` name-for-name matches `grep -rhoE 'STONIC_[A-Z_]+'` results; whichever option was chosen is verified by a test | 0.5 |
| R-07 | Version lies: `pyproject.toml` (`stonic-v3` 0.3.0), `package.json:4` (1.0.0), `stonic/app/api.py:102` ("STONIC V2" 0.2.0), `README.md` (`stonic-v2==0.2.0`) | One source of truth (e.g. `package.json` version read into the backend via `backend/stonic_agent/__init__.py`), everything else derived or deleted | `grep -rn '0\.2\.0\|0\.3\.0\|stonic-v2'` finds only historical docs | 0.5 |
| R-08 | Patch/release artefacts committed at root: `README.txt`, `PATCH-INSTRUCTIONS.txt`; `docs/V3_AUDIT.md:38-42` already calls such files "should not ship" | Move to `docs/patches/` (or delete) and seed `CHANGELOG.md` with Keep-a-Changelog | Root contains no single-use install/patch notes | 0.5 |

---

## 4. Phase 2 — Security hardening (4 days, blocking)

**Goal:** the safety guarantees the docs claim are enforced by code, not by the model's goodwill.

### R-10 (HIGH) — Confirmation must be tool-declared, not model-declared

- **Evidence:** `backend/stonic_agent/scheduler.py:206` → `if spec.get("sensitive") and c.settings()["confirm_high_risk"]`. `sensitive` comes from the LLM's plan JSON; `backend/stonic_agent/planner.py:25` only *asks* the model to set it. The tool's own `risk` field (`backend/stonic_agent/tools/registry.py:18`) is never consulted. Contrast the correct pattern in `stonic/tasks/engine.py:131` (`tool.level >= PermissionLevel.SENSITIVE`).
- **Action:** add `Tool.requires_confirmation` (or derive from `risk in {"high","critical"}` + `side_effects`), and gate on `spec_risk or plan_sensitive`. Keep the model flag as an *additional* trigger, never the only one. Mirror the rule in `/v1` (`backend/stonic_agent/gen1_api.py`) so the Allow/Deny bar text states the tool, not just the goal.
- **Acceptance test:** new case in `backend/tests/test_gen1_api.py`: a plan step with `sensitive` **omitted** but `tool: "input.type"` / any `risk="high"` tool must still emit `task.confirmation` and must not execute until approved. Add the inverse test (low-risk tool with `sensitive:true` still asks).
- **Effort:** 1.0

### R-11 (HIGH) — Electron and audit surface

- **Evidence:** `package.json:57` `electron ^33.2.0` → installed 33.4.11; latest 45.8.2. `npm audit`: `electron` high (ASAR integrity bypass), 5 critical / 13 high overall (mostly build toolchain: `vite`, `vitest`, `tinypool`, `tar`, `cross-spawn`).
- **Action:** upgrade `electron` to the current supported major and re-run the e2e harness (`scripts/e2e-main.cjs`) on Windows; upgrade `vite`/`vitest`/`electron-builder` in the same PR if the build stays green; enable `npm audit --omit=dev` as a CI gate (fail on high+).
- **Acceptance:** `npm audit --omit=dev` → 0 high/critical; `scripts/run-e2e.sh` (or its Windows equivalent) still passes 38/38.
- **Effort:** 1.5

### R-12 (HIGH) — One secret store, honest about its strength

- **Evidence:** `PRIVACY.md:2` promises Windows Credential Manager. Gen 1 silently falls back to memory-only (`backend/stonic_agent/config.py:86-113`); verified live: `/v1/settings` returned `secret_protection: "memory-only"` and a saved key never reached disk. `keyring` is in `backend/requirements.txt` but **not** in `pyproject.toml`, so the documented `Setup-Stonic.cmd` path (which runs `uv sync` only) never installs it. V3 uses a third mechanism (`stonic/security/secrets.py`, DPAPI file, raises on non-Windows).
- **Action:** (a) remove the silent fallback — if no OS keyring backend exists, report it at startup and in `/v1/settings`, and refuse to display "saved" unless persisted; (b) make the setup path install the dependency that provides the OS store; (c) update `PRIVACY.md` to describe the mechanism actually used, per platform.
- **Acceptance:** on clean Windows, save a Gemini key → restart the app → key still present and `/v1/settings` shows `windows-credential-manager`; with the keyring removed, the UI shows a blocking warning instead of a false "saved".
- **Effort:** 1.0

### R-13 (MEDIUM) — Token transport hygiene

- **Evidence:** `backend/stonic_agent/app.py:469` accepts the WebSocket token from `?token=` (everywhere else uses the `x-stonic-token` header). The Origin check in the same expression allows `null` and `file://`.
- **Action:** accept the header first (Electron already sends `x-stonic-token`, `electron/main.ts:63`) and treat query-token as deprecated; drop `null`/`file://` unless a concrete client needs it.
- **Acceptance:** `/ws` rejects a query-only token once the header path is in use; e2e still passes.
- **Effort:** 0.5

---

## 5. Phase 3 — Build, install and run must be provable (4 days)

**Goal:** exactly one install path, one packaging path, one Python version — each demonstrated on a clean Windows VM.

| ID | Evidence | Action | Acceptance | Effort |
|---|---|---|---|---|
| R-20 | `Setup-Stonic.cmd` runs `uv sync --extra test` (pyproject deps only → no `keyring`, no `pywinauto`/`pyautogui`/`mss`), then `Start-Stonic.cmd` → `npm start` → `electron/main.ts:44-48` spawns plain `python` because `STONIC_PYTHON` is never set | Make Setup install `backend/requirements-windows.txt`, write `STONIC_PYTHON` (user or machine scope) to the venv interpreter, and fail loudly if the agent venv is not importable | Fresh Windows 11 account: `Setup-Stonic.cmd` → `Start-Stonic.cmd` → window opens, agent state `ready`, Settings→Providers can test a real key, PC control tools become available after enabling them | 1.5 |
| R-21 | `scripts/setup-windows.ps1:6` installs `backend/requirements-dev.txt` — **file does not exist** | Either add the file (pytest, ruff, pyinstaller) or point at the existing requirement files | Script runs to completion from a clean checkout | 0.5 |
| R-22 | Three Python versions declared: `pyproject.toml` `>=3.12,<3.13`, `.python-version` `3.12`, `scripts/build-windows-installer.ps1:16` forces `py -3.11`, `RELEASE-INSTALLER.md:9` repeats 3.11. `stonic/agent/memory.py:108` is 3.12-only syntax | Choose 3.12 for everything (the only version the code is valid on) and update the ps1, the installer doc and CI | `grep -rn '3\.11' scripts/ *.md` shows only historical notes | 0.5 |
| R-23 | Two packaging definitions disagree: `package.json:17` collects `sounddevice`/`_sounddevice`; `scripts/build-windows-installer.ps1:47` does not (`PATCH-INSTRUCTIONS.txt` describes exactly this bug being fixed in one place only) | Single PyInstaller invocation referenced by both `npm run dist` and the ps1 | Built installer: voice test passes from the packaged app on a machine without dev Python | 1.0 |
| R-24 | `pytest` at repo root collects only `tests/` (`pyproject.toml:29` `testpaths`), silently skipping `backend/tests/`; docs instruct bare `pytest` | Point `testpaths` at every suite (or add a root `conftest.py`) and make `npm test` run both | `pytest -q` from root runs Gen 1 and any retained Python suites | 0.5 |

---

## 6. Phase 4 — Privacy and repository hygiene (2 days)

| ID | Evidence | Action | Acceptance | Effort |
|---|---|---|---|---|
| R-30 | `backend/Desktop/screen_capture.png` — full desktop screenshot of the author's machine (taskbar, date, chat history, "3 unread messages"); `downloads_path.txt` → `C:\Users\alfaa/Downloads` and **referenced by no code**; `scripts/validate_windows_report.json` exposes host OS build and app/device counts; `scripts/e2e-python.sh:2` hardcodes `/home/claude/venv/bin/python` | `git rm` all four; replace the e2e python shim with env-driven discovery; keep genuine product screenshots only under `docs/screens/` and only after a review pass | `git ls-files` contains no user path, host report or desktop capture; `grep -rn '/home/' scripts/` is empty | 0.5 |
| R-31 | History is one squash commit (`689a6f2`), so deleted binaries survive in objects | Decide: rewrite history before the first public push, or keep the repo private | If public: `git log --all -- backend/Desktop/screen_capture.png` shows nothing | 0.5 |
| R-32 | No secret scanning; nothing prevents the next key from being committed | Add `gitleaks` (pre-commit + CI) and a documented rotation procedure in `SECURITY.md` | A test key placed in a file is blocked by the pre-commit hook | 0.5 |
| R-33 | `.gitignore` covers `dist/`, `data/`, `*.db`, `*.log` — good — but there is no rule for stray runtime captures (`backend/Desktop/`, `downloads_path.txt`, `.runtime/`) | Add explicit ignore rules and a `docs/`-only policy for images | `git status --ignored` shows captures ignored, not tracked | 0.5 |

---

## 7. Phase 5 — Tests and CI (4 days)

| ID | Evidence | Action | Acceptance | Effort |
|---|---|---|---|---|
| R-40 | `playwright.config.ts:6` starts `scripts/dev.mjs` as the web server on `:15173`, but `dev.mjs` only builds and launches Electron and ignores `STONIC_UI_PORT`; `@playwright/test` is absent from `package.json`; the specs assert Gen 1-incompatible strings ("LOCAL WORKSPACE", "CONNECT AI") that exist only in `ui/App.tsx` | Pick one: (a) delete Playwright and promote `scripts/e2e-main.cjs` (real Electron + real agent, 38 checks) as *the* e2e gate; or (b) make Playwright real. Recommended: (a) | `npm run e2e` exists, runs the harness, fails the build on a red check | 1.5 |
| R-41 | No `.github/` at all; `scripts/build-windows-installer.ps1` is the only thing that runs checks, and only a human triggers it | Add `ci.yml`: typecheck → vitest → build; backend job (3.12) running `test_gen1_api.py` + `legacy_backend_suite.py`; `npm audit --omit=dev`; gitleaks | A PR with a broken type or failing backend test cannot merge | 1.0 |
| R-42 | No linter/formatter config in the repo (`eslint`, `prettier`, `ruff`, `.editorconfig` — none); several modules are written as dense one-liners (`stonic/security/secrets.py`, `desktop/main.cjs:1-40`) which makes review of security code impractical | Add `ruff` (Python) + `eslint`+`prettier` (TS) with a permissive first-pass config, then ratchet; format the security-critical modules by hand | `npm run lint` and `ruff check` are green and in CI | 1.0 |
| R-43 | Test counts in docs disagree (54 vs 265/272 vs 323) | Generate the number into `docs/BUILD_STATUS.md` from CI, never hand-write it | Doc shows the CI-generated count | 0.5 |

---

## 8. Phase 6 — Governance and release (3 days)

| ID | Evidence | Action | Acceptance | Effort |
|---|---|---|---|---|
| R-50 | No `LICENSE` (README says "Add the project's actual license here… Do not claim a license that has not been added"), no `CONTRIBUTING.md`, no `SECURITY.md`, no `CHANGELOG.md`, no issue/PR templates | Add all five; choose a license deliberately (note bundled Electron/Chromium notices) | GitHub repo header shows a license; SECURITY.md gives a private disclosure route | 1.0 |
| R-51 | `THIRD_PARTY_NOTICES.md` is a hand-written summary that says "regenerate with `npx license-checker` / `pip-licenses` before release" — not done | Generate notices from the lockfiles in CI; add SPDX/SBOM artefact to the release | Notices regenerate cleanly and match `package-lock.json` + Python lock | 0.75 |
| R-52 | `RELEASE-INSTALLER.md` already states the installer is unsigned and SmartScreen will warn | Code-sign the NSIS installer (or document acceptance explicitly), plus clean-machine checklist runs: launch, Start/Stop AI, provider test, voice with a real key, PC control, Visual Hub, upgrade, uninstall data retention | Signed artefact + completed checklist attached to the release | 1.0 |
| R-53 | `docs/ARCHITECTURE.md`, `docs/BUILD_STATUS.md`, `docs/VOICE.md`, `PRIVACY.md`, `Setup-Stonic.cmd` contradict each other about voice and about which product exists | After R-01, rewrite the four docs to one architecture; delete the rest into `docs/archive/` | No doc claims a subsystem that is absent, or omits one that ships | 0.5 |

---

## 9. Sequencing and exit criteria

| Week | Phases | Exit criteria (all must hold) |
|---|---|---|
| 0 | Phase 0 + R-04 | ADR merged; `README.md` conflict-free; one product tree remains |
| 1 | R-05, R-06, R-07, R-08, R-20, R-21, R-22 | Fresh Windows install works end-to-end; `.env` story is truthful; one version string |
| 2 | R-10, R-11, R-12, R-13, R-23 | Confirmation test for high-risk tool without model flag passes; `npm audit --omit=dev` clean; secret survives restart; packaged installer works |
| 3 | R-24, R-30, R-31, R-32, R-33, R-40, R-41 | CI red-blocks regressions; no personal data tracked; single e2e gate |
| 4 | R-42, R-43, R-50, R-51, R-52, R-53 | Lint green, license/security/contributing in place, signed release with generated notices |

### Definition of Done (per task)
1. Code + tests merged on the branch, CI green.
2. The finding's evidence line is deleted or disproven (no doc-only fixes for code problems).
3. `CHANGELOG.md` entry added under the right heading.
4. If a doc claim changed, the claim is now generated or test-linked.

### Release checklist (run before every tag)
```
npm ci && npm run typecheck && npm test && npm run build
cd backend && python -m pytest tests/test_gen1_api.py -q && python tests/legacy_backend_suite.py
npm run e2e                  # real Electron + real agent
npm audit --omit=dev         # 0 high/critical
gitleaks detect --no-git
```
…then a clean Windows 11 account: install → launch → provider test → Start/Stop AI → voice with a real key → PC control → Visual Hub → uninstall (data retention check).

---

## 10. Verification playbook (commands proven to work on this checkout)

```bash
# Node
npm ci --ignore-scripts          # electron binary needs a script-enabled ci on Windows/macOS
npm run typecheck                # renderer + electron tsconfigs
npm run build                    # vite renderer + esbuild electron bundle
npx vitest run                   # 3 tests

# Python (Gen 1 backend, works on 3.11 and 3.12)
python -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt pytest pytest-asyncio
cd backend && python -m pytest tests/test_gen1_api.py -q      # 17 passed
python tests/legacy_backend_suite.py                          # 27/27 passed

# Live smoke (no provider key needed)
STONIC_TOKEN=t STONIC_PORT=8799 STONIC_DATA_DIR=/tmp/d python -m stonic_agent &
curl -s -H "x-stonic-token: t" http://127.0.0.1:8799/health          # 200
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8799/health # 401
curl -s -H "x-stonic-token: t" http://127.0.0.1:8799/v1/settings      # masked secrets + secret_protection

# Python 3.12 only (V3 suite, if R-01 keeps it)
pytest -q                        # requires 3.12; PortAudio for voice tests
```
Known sandbox limits: no Windows, no real mic/speaker, no PortAudio, no 3.12 binary, Electron binary not downloaded (`--ignore-scripts`). Every Windows-only claim must be re-verified on the target machine — mark it "Windows-side check" exactly as `docs/V3_AUDIT.md` already does.

---

## 11. Risk register / open questions

| Risk | Impact | Mitigation |
|---|---|---|
| R-01 chooses V3 instead of Gen 1 | Every phase inverts; deletion lists swap | Decide in Phase 0 and write the ADR before touching code |
| `electron` major upgrade breaks overlay/DPI behaviour | Overlays are the product's signature | Upgrade with `scripts/e2e-main.cjs` screenshots before/after; keep the upgrade isolated in its own PR |
| Removing the silent `memory-only` fallback annoys users on systems without a keyring | Support load | Fail loud **and** actionable: link to the fix, keep the env-var override (`STONIC_GEMINI_API_KEY`) documented |
| Deleting `ui/`/`stonic/` loses unfinished V3 work | Lost effort | Archive as tag + `docs/archive/V3/` notes before deletion |
| History rewrite (R-31) disrupts anyone who already cloned | Force-push pain | Decide before the first public release; otherwise keep private |

Open questions for the owner:
1. R-01: Gen 1 or V3 as the shipping product? (Everything else keys off this.)
2. R-03: is voice a launch feature or an experiment?
3. Is the repo going public (history rewrite window) or staying private?
4. Should `.env` be supported, or are environment variables + Settings UI the only path?

---

*This roadmap deliberately contains no code changes. Each task is written so it can be lifted into a GitHub issue as-is: ID, evidence, action, acceptance test, effort.*
