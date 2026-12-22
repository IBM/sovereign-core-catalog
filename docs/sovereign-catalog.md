# IBM Sovereign Core public catalog

---

## Table of contents

1. [What is the IBM Sovereign Core public catalog?](#what-is-the-ibm-sovereign-core-public-catalog)
2. [The 5 pillars of sovereign attributes](#the-5-pillars-of-sovereign-attributes)
3. [Repository structure](#repository-structure)
4. [Asset lifecycle states](#asset-lifecycle-states)
5. [Contribution flow & lifecycle](#contribution-flow--lifecycle)

---

## What is the IBM Sovereign Core public catalog?

A governed, Git-backed public catalog powering the Sovereign Core platform catalog. Partner listings have historically lived in spreadsheets and wikis — stale, unvalidated, and with no way to verify sovereignty claims programmatically. The Sovereign Core Catalog solves this with a public Git repository on **github.com/IBM** where all catalog entries are structured YAML validated by CI on every PR. Partners contribute via pull request, IBM reviews and merges, and the repo feeds both the Public Catalog UI and the deployment engine, providing a governed onboarding path for partners and ISVs.

> **Design principle:** The repo stores only metadata, compliance pointers, and deployment references. No binaries, no secrets, no product code. All actual artifacts remain in vendor-owned OCI registries.

| Metric | Count |
|---|---|
| Component types | 4 |
| Partner companies | 7 |
| Catalog entries | 43 |
| JSON schemas | 6 |

Browse the public catalog at [www.ibm.com/products/sovereign-core/catalog](https://www.ibm.com/products/sovereign-core/catalog)

---

## The 5 pillars of sovereign attributes

### Pillar 1 — Sovereignty & legal jurisdiction
- Corporate HQ & ultimate parent HQ
- Air-gap capability declaration
- External dependency endpoints (must be empty or redirectable)
- SBOM format & base image provenance

### Pillar 2 — Kubernetes architecture & day-2
- Delivery mechanism (Helm / Operator / Kustomize)
- Target Kubernetes & OCP versions
- CSI access modes & snapshot support
- Node selectors & resource guarantees

### Pillar 3 — Security & infrastructure isolation
- Pod Security Standard (`restricted` / `baseline` / `privileged`)
- Read-only root filesystem
- RBAC scope (namespace-isolated vs cluster-wide)
- FIPS 140-3 compliance
- KMS / HSM integration

### Pillar 4 — Compliance, auditing & certification
- Framework attestations (BSI-C5, SecNumCloud, FedRAMP, Gaia-X)
- Verifiable credentials from third-party auditors
- Structured audit log output (stdout/stderr JSON)
- OpenTelemetry / FluentBit SIEM mapping

### Pillar 5 — Ecosystem & commercial models
- Offline / disconnected licensing (BYOL or Marketplace-Metered)
- Offline licence validation mechanism
- Support personnel security clearance level
- Remote access prohibition declaration (no inbound VPN / reverse tunnel)

> All sovereignty claims are **self-declared by the vendor**. IBM does not independently audit or certify any claim. Customers are responsible for independent validation before deployment.

---

## Repository structure

Two-step model: company identity first, component listing second.

```
sovereign-core-catalog/
├── .github/workflows/            # CI — code quality and schema validation on PRs
├── companies/                    # WHO you are — one profile per organisation
│   └── <company-slug>/
│       └── profile.yaml          # Jurisdiction, certifications, contact
├── components/                   # WHAT you are listing
│   ├── software/                 # K8s operators, Helm charts, apps
│   │   └── <company>/<product>/
│   │       ├── <version>/
│   │       │   ├── metadata.yaml
│   │       │   └── schema.json       # Open-source products only (imported into the platform via BYOP)
│   │       └── sovereigncore_ext/helm/
│   │           └── values-mapping.yaml   # One-click deploy overlay
│   ├── ai-models/                # Foundation models & weights
│   │   └── <company>/<model>/
│   │       └── metadata.yaml
│   ├── hardware/                 # GPUs, servers, storage, HSMs
│   │   └── <company>/<product>/
│   │       └── metadata.yaml
│   ├── services/                 # MSPs, hosting, SI, audit partners
│   │   └── <company>/<service>/
│   │       └── metadata.yaml
│   └── golden-patterns/          # Reviewed step-by-step reference guides (guide lives in docs/golden-pattern/)
│       └── <company>/<pattern>/
│           └── metadata.yaml
├── schemas/                      # YAML schemas — one per resource kind (machine-readable)
│   └── samples/                  # Annotated contributor templates — one per resource kind
├── scripts/                      # Catalog import tooling
└── docs/                         # Governance, onboarding, and briefing docs
```

> **The two-step rule:** Every partner must first submit a `companies/<slug>/profile.yaml` PR and have it merged before any component listing is accepted. The `companyRef` field in every metadata file must point to an existing company profile. CI checks the format of `companyRef` and that `companies/<slug>/profile.yaml` exists; the IBM reviewer confirms the profile belongs to the same vendor.

---

## Asset lifecycle states

Every catalog entry carries a `lifecycleStatus` field that controls the Public Catalog visibility and deployment eligibility. CI checks that the value is one of the allowed states. The order of transitions (`draft` → `review` → `approved`) is controlled by IBM review of each PR.

```
                    ┌─────────────────────────────────────────────────────┐
                    │                                                     │
   Partner          │  CI pass +        IBM reviewer      Owner marks     │  Removed from
   submits PR       │  IBM queued       approves &        end-of-life     │  active feed;
       │            │  for review       merges PR              │          │  retained for
       ▼            │      │                │                  ▼          │  audit
   ┌───────┐        │  ┌────────┐      ┌──────────┐      ┌────────────┐   │  ┌─────────┐
   │ Draft │ ──────►│  │ Review │─────►│ Approved │─────►│ Deprecated │───┼─►│ Retired │
   └───────┘        │  └────────┘      └──────────┘      └────────────┘   │  └─────────┘
       ▲            │      │                                              │
       └────────────┼──────┘                                              │
     Review         │  Changes requested                                  │
     feedback       └─────────────────────────────────────────────────────┘
```

| State | Storefront | Deployable | Description |
|---|---|---|---|
| `draft` | Hidden | No | Entry submitted, CI validation pending |
| `review` | Hidden | No | CI passed, awaiting IBM reviewer approval |
| `approved` | Public | Yes | Merged to main, visible in the Public Catalog |
| `deprecated` | Visible with warning | Discouraged | End-of-life signalled, successor available |
| `retired` | Hidden | No | Removed from active catalog, retained for audit |

---

## Contribution flow & lifecycle

### Asset lifecycle states

```
Draft → Review → Approved → Deprecated → Retired
  │        │         │           │            │
Partner  CI pass  IBM merges  Owner flags  Removed from
submits  queued   PR          end-of-life  feed; retained
PR       for                              for audit
         review
```

### Three-stage partner contribution

**Stage 1 — Join: submit your company profile**
Fork repo → create `companies/<your-slug>/profile.yaml` → run `pre-commit run --all-files` and fix any problem it reports (see [PR validation](pr-validation.md)) → open PR titled `[Company Join] Your Company Name`. Must be merged before any component PR.

**Stage 2 — List: propose a component**
Create the metadata file under `components/<type>/` using a template from `schemas/samples/` → run `pre-commit run --all-files` and the schema check, and fix any problem they report (see [PR validation](pr-validation.md)) → open PR titled `[New Listing] Software: Acme — ProductName v1.0`. CI validates the file against its schema automatically.

**Stage 3 — Maintain: keep your listing current**
New version? Add a new `<version>/` folder via PR. Deprecating? Update `lifecycleStatus: deprecated`. Withdrawing? Set `lifecycleStatus: retired`. All changes via PR — never direct push to main.

> **Two CI workflows run automatically on pull requests:**
> - **Code Quality** (every PR) — formatting, lint, whitespace, line endings, and secret scan.
> - **Schema Validation** (PRs that change YAML under `components/`, `companies/` or `schemas/`) — schema correctness, required fields, and allowed values for taxonomy fields.
>
> Run the same checks locally first, so CI does not fail your PR. Human IBM review happens only after CI passes.
