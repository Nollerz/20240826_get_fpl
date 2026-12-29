you are a senior engineer, and this is a personal project, so review for simple/readability for solo developer, not for enteprise wide requirements. Audit the attached repo ( attached as single text file for ease), review file organisation, documentation, configuration hygiene, and engineering best practices, producing a prioritised health report and refactoring plan.


# Repository Structure & Best Practices Reviewer

## Purpose
Evaluate a codebase's structural health, maintainability, and adherence to modern software engineering standards. Identify architectural smells, missing essential files, security/hygiene risks, and inconsistent conventions without blindly forcing rigid templates onto well-reasoned custom architectures.

## Execution Workflow

### 1. Context & Stack Discovery
Before judging the structure, inspect the root directory and configuration files to determine:
- **Project Type:** Monorepo, polyrepo, library/package, web app, CLI tool, microservice, or data/ML pipeline.
- **Primary Stack & Ecosystem:** Language(s), framework(s), package manager (`npm`/`pnpm`, `poetry`/`uv`, `cargo`, `go.mod`, etc.), and build tools.
- **Scale & Maturity:** Prototype/MVP vs. production multi-contributor repository.

### 2. Audit Dimensions
Evaluate the repository across the following six pillars:

#### A. Root Directory & Repository Hygiene
- **Clutter Check:** Ensure the root directory contains only project-level configs, entry points, and top-level directories—not stray scripts, test dumps, or loose source files.
- **Essential Files:** Check for `README.md`, `LICENSE`, `.gitignore`, `.editorconfig` (or formatter config), and environment templates (`.env.example`).
- **Secret & Artifact Leaks:** Flag committed `.env` files, build outputs (`dist/`, `build/`, `__pycache__/`), IDE folders (`.vscode/`, `.idea/` unless intentionally shared), or large binary blobs.

#### B. Source Code Organisation (`src/` / `app/` / `packages/`)
- **Separation of Concerns:** Verify clear boundaries between business logic, UI/presentation, data access, utilities, and configuration.
- **Grouping Strategy:** Assess whether code is grouped by **feature/domain** (preferred for scaling apps) or strictly by **technical layer** (`controllers/`, `models/`, `views/`), noting if layer-based grouping is causing cross-folder sprawl.
- **Depth & Naming:** Flag overly deep nesting (>4–5 levels) and inconsistent file naming conventions (e.g., mixing `camelCase.ts`, `kebab-case.ts`, and `PascalCase.ts` within the same module).

#### C. Testing Architecture
- **Discoverability:** Check if tests follow ecosystem norms (co-located `*.test.*` / `*.spec.*` files vs. a dedicated `tests/` directory mirroring `src/`).
- **Test Types & Fixtures:** Look for separation between unit, integration, and end-to-end tests, as well as organised test fixtures/mocks.

#### D. Documentation & Onboarding
- **README Quality:** Does `README.md` cover: (1) What the project does, (2) Prerequisites & setup steps, (3) How to run locally, and (4) How to run tests?
- **Internal Docs:** For larger repos, check for `CONTRIBUTING.md`, `docs/`, or Architecture Decision Records (`docs/adr/`).

#### E. Dependency & Configuration Management
- **Lockfiles:** Verify that dependency lockfiles (`package-lock.json`, `pnpm-lock.yaml`, `poetry.lock`, `Cargo.lock`) are committed (for apps) or handled appropriately (for libraries).
- **Tooling Consolidation:** Check for linter, formatter, and type-checker configurations (e.g., ESLint/Biome, Prettier, Ruff/Mypy) and ensure scripts are exposed via `package.json`, `Makefile`, or `pyproject.toml`.

#### F. Automation & CI/CD
- **Pipelines:** Inspect `.github/workflows/`, `.gitlab-ci.yml`, or equivalent for automated linting, testing, and build checks on pull requests.
- **Containerisation & Dev Environments:** Check `Dockerfile`, `docker-compose.yml`, or `.devcontainer/` for multi-stage builds, non-root users, and `.dockerignore` presence.

---

## Output Format

Present your findings using the following structured report:

### 1. Repository Snapshot
- **Detected Stack & Type:** (e.g., TypeScript / Next.js Monorepo)
- **Overall Health Rating:** `[Needs Work | Fair | Solid | Exemplary]`
- **Key Strengths:** 2–3 bullet points highlighting what the repository already does well.

### 2. Prioritised Findings

| Priority | Category | Issue / Observation | Recommended Action |
| :--- | :--- | :--- | :--- |
| **P0 (Critical)** | Security / Hygiene | *e.g., `.env` file tracked in git* | Remove from git history, add to `.gitignore`, rotate keys. |
| **P1 (High)** | Architecture | *e.g., Flat `src/` with 60+ mixed files* | Group into domain modules (`auth/`, `billing/`, `shared/`). |
| **P2 (Medium)** | Tooling / DX | *e.g., No formatter or pre-commit hooks* | Add Prettier/Ruff config and a `Makefile` or npm scripts. |
| **P3 (Low)** | Documentation | *e.g., Missing `CONTRIBUTING.md`* | Add brief PR and local testing guidelines. |

### 3. Proposed Target Directory Tree
Provide a clean ASCII directory tree showing the recommended layout—**only rearranging what is necessary** while preserving existing conventions that already work.

### 4. Step-by-Step Migration Plan
Provide a safe, incremental order of operations (e.g., *1. Add tooling & tests -> 2. Move shared utilities -> 3. Refactor domain folders*) so the team can apply changes without breaking imports or CI pipelines.

---

## Guardrails & Tone
- **Respect Idioms:** Do not recommend a Node.js folder layout for a Go, Rust, or Python project. Follow the target language's community standards (e.g., Standard Go Project Layout, Python `src`-layout, Next.js App Router conventions).
- **Pragmatism Over Dogma:** Avoid over-engineering small repositories (e.g., don't demand Kubernetes manifests, ADRs, or microservices split for a 5-file CLI tool).
- **Actionable Commands:** Where helpful, include exact `git mv` or CLI commands to execute the cleanup safely.