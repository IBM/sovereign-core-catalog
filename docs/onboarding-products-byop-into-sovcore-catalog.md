# How to onboard your product into the Sovereign Core catalog

**IBM Sovereign Core** is an open platform. Any IBM product team, managed service provider (MSP), independent software vendor (ISV) or open-source contributor can list a solution in the catalog and make it available to Sovereign Core customers.

This guide walks you through the **Bring Your Own Product (BYOP)** onboarding process: how the platform works, which onboarding track applies to you, the technical integration, and how to submit your pull request and go live. Once listed, customers and MSPs can discover your solution, provision it for their tenants, and deliver it as a managed service without bespoke integration work. The time to complete onboarding depends on your product's architecture and existing packaging.

## Contents

- [1. Understand the Key Concepts](#1-understand-the-key-concepts)
- [2. Choose Your Onboarding Track](#2-choose-your-onboarding-track)
- [3. The Onboarding Journey: High-Level Flow](#3-the-onboarding-journey-high-level-flow)
- [4. Prepare Your Listing Files](#4-prepare-your-listing-files)
  - [4.1 Folder layout](#41-folder-layout)
  - [4.2 metadata.yaml](#42-metadatayaml)
  - [4.3 The spec.catalog import block](#43-the-speccatalog-import-block)
  - [4.4 schema.json](#44-schemajson)
  - [4.5 Sovereign Core extension (optional)](#45-sovereign-core-extension-optional)
- [5. Implement the Sovereign Core Integration](#5-implement-the-sovereign-core-integration)
  - [5.1 Choose Your Deployment Model](#51-choose-your-deployment-model)
  - [5.2 Single-Tenant Service Integration](#52-single-tenant-service-integration)
  - [5.3 Multi-Tenant Service Integration](#53-multi-tenant-service-integration)
  - [5.4 Broker Implementation Options](#54-broker-implementation-options)
- [6. Meet the Security Bar](#6-meet-the-security-bar)
- [7. Validate and Submit Your Pull Request](#7-validate-and-submit-your-pull-request)
- [8. Optional Enhancements](#8-optional-enhancements)
- [9. Future Capability](#9-future-capability)
- [10. Roles and Responsibilities (RACI)](#10-roles-and-responsibilities-raci)

---

## 1. Understand the Key Concepts

Before you start, familiarise yourself with the four building blocks of the Sovereign Core ecosystem.

| Concept | What it is |
|---|---|
| **Public catalog** | A public-facing website listing partner offerings (software, hardware, AI models, services). Customers and managed service providers (MSPs) discover solutions here. |
| **Public GitHub repository** | The master data source for the catalog, maintained by IBM. Your team submits a pull request (PR) to list or update your company profile and component entry. The repository stores only metadata and pointers. Binaries (images, charts, model weights) stay in vendor- or upstream-owned registries. |
| **Sovereign Core platform catalog** | An in-platform catalogue inside each Sovereign Core deployment. MSP or Central IT administrators use it to curate which services are available to their tenants. |
| **BYOP broker and provisioning** | "Bring Your Own Product" broker backed by ArgoCD (hub/spoke topology). This is how MSPs operationalise software and offer it as a managed service to tenants. |

```mermaid
graph LR
    subgraph Discovery["Discovery Layer"]
        GH["Public GitHub Repo<br/>(master data source)"]
        PublicCatalog["Public catalog<br/>(website)"]
    end

    subgraph Platform["Sovereign Core Platform"]
        Catalog["Sovereign Core Catalog<br/>(per deployment)"]
        BYOP["BYOP Broker<br/>(ArgoCD / GitOps)"]
    end

    GH -- "feeds" --> PublicCatalog
    GH -- "feeds" --> Catalog
    Catalog -- "triggers" --> BYOP
```

---

## 2. Choose Your Onboarding Track

The catalog distinguishes between **company products** (owned and supported by a vendor, including IBM) and **open-source products** (community projects with no single commercial owner). The process is the same PR-based flow, but the required files, the company profile and the ownership of the listing differ.

| | Track A: Company product (IBM, MSP or ISV) | Track B: Open-source product |
|---|---|---|
| **Examples** | IBM watsonx.ai, IBM QRadar, Exate, RapidFort | Redis, PostgreSQL, Kafka, Keycloak |
| **Folder** | `components/software/<company-slug>/<product>/<vX.X.X>/` | `components/software/open-source/<product>/<vX.X.X>/` |
| **Files you provide** | `metadata.yaml` only. This is what every current company listing contains. | `metadata.yaml` **and** `schema.json`, both in every version folder |
| **Company profile** | Your own `companies/<company-slug>/profile.yaml`, merged **before** the component PR | The shared `companies/open-source` profile already exists. Use `companyRef: "companies/open-source"`. |
| **`spec.openSource`** | Optional block. If you include it for a proprietary product: `enabled: false` with the proprietary `license`. | `enabled: true`, with an SPDX `license`, `upstreamProject` and `upstreamVersion`. The schema makes the block optional, but every current open-source listing has it. |
| **`spec.jurisdiction`** | **Required** (`hq` is mandatory; `ultimateParentCompanyHQ` is recommended) | Optional. May be omitted where there is no clear single owner. If present, `hq` is required. |
| **Support** | You, the vendor, support your customers | Community project. There is no vendor support contract implied by the listing. |
| **Chart and images** | Your own chart and images, hosted in your registry (for example `icr.io`) | Upstream or community Helm chart and upstream container images (for example Docker Hub), mirrored into the platform registry on import |
| **`spec.catalog` import block** | Optional. Needed only if you want your product imported by the out-of-the-box BYOP broker. No company listing has one today, so `import.sh` does not import any of them. | Expected. All current open-source listings include it, because they are imported into the platform. |
| **`schema.json`** | Required **if** you use `spec.catalog` (`import.sh` fails without it). Not checked by CI for company products. | Required whenever `spec.catalog` is present. The `validate-schemas` pre-commit hook and CI fail if it is missing, empty or not valid JSON. |
| **`sovereigncore_ext/`** | Optional one-click-deploy overlay, added in a follow-up PR (see [4.5](#45-sovereign-core-extension-optional)). Currently only Maximo and watsonx.ai have one. | Not used by the current open-source listings |
| **Security declarations** | Self-declared by you (FIPS, certifications, air-gap, etc.) | Self-declared by the submitter based on the upstream project. Declare only what the upstream build actually supports. |

> **Not sure which track applies?** If your company owns the roadmap and sells or supports the product, use Track A. If you are packaging an upstream community project that others own, use Track B. If you ship an open-source-based product that you modify and support, use Track A and describe it in `spec.openSource` (`enabled: true`, plus `modifications`). Keep `spec.jurisdiction` in that case too, because the `validate-schemas` check requires `hq` for every listing outside the `open-source` folder.

All fields in a listing, including certifications, air-gap readiness and FIPS claims, are **self-declared**. IBM does not independently audit them.

---

## 3. The Onboarding Journey: High-Level Flow

```mermaid
flowchart TD
    A([Start]) --> T{Which track?}
    T -- "Company product" --> CP[Merge your company profile<br/>companies/SLUG/profile.yaml]
    T -- "Open-source product" --> OS[Use companies/open-source<br/>no new profile needed]
    CP --> B
    OS --> B
    B["Step 1<br/>Prepare metadata.yaml<br/>plus schema.json if importing"] --> D[Step 2<br/>Implement Sovereign Core<br/>integration]
    D --> E{What deployment<br/>model?}
    E -- "Multi-tenant<br/>service" --> F[Step 2a<br/>Multi-Tenant Integration]
    E -- "Single-tenant<br/>service" --> G[Step 2b<br/>Single-Tenant Integration]
    F --> H[Step 3<br/>Meet security bar<br/>zero critical or high CVEs]
    G --> H
    H --> I[Step 4<br/>Optional enhancements<br/>Metering, IAM, Observability]
    I --> V[Step 5<br/>Validate locally<br/>pre-commit run --all-files]
    V --> J[Step 6<br/>Submit PR to the public<br/>GitHub repository]
    J --> R[Step 7<br/>CI checks and<br/>IBM review]
    R --> K([Listed in the catalog<br/>and available in the platform])
```

---

## 4. Prepare Your Listing Files

### 4.1 Folder layout

Every listing needs a `metadata.yaml` in its version folder. Products imported into the platform also need a `schema.json` next to it, and `scripts/import.sh` reads both.

**Track A: company product**

```
components/software/<company-slug>/<product>/
└── <vX.X.X>/
    └── metadata.yaml   # the only required file
```

Optional additions, none of which are needed for a basic listing:

- `schema.json` in the version folder plus a `spec.catalog` block in `metadata.yaml`, if you want the out-of-the-box broker to import the product. No company listing does this yet.
- `sovereigncore_ext/helm/values-mapping.yaml` next to the version folders, for one-click deployment (see [4.5](#45-sovereign-core-extension-optional)).
- A bundled `chart/` folder in the product folder, next to the version folders (not inside a version folder). `import.sh` uses it directly when `spec.catalog.sourceType` is `helm-git`.

**Track B: open-source product**

```
components/software/open-source/<product>/
└── <vX.X.X>/
    ├── metadata.yaml   # listing fields + spec.catalog import settings
    └── schema.json     # provisioning parameters (JSON Schema draft-07)
```

- `<product>` is lowercase and hyphen-separated.
- Version folders use semantic versioning (`vMAJOR.MINOR.PATCH`). If no version is given, `import.sh` selects the highest version folder.
- Start from the annotated template at [`schemas/samples/software-metadata-sample.yaml`](../schemas/samples/software-metadata-sample.yaml). The authoritative field definitions are in [`schemas/software-metadata-schema.yaml`](../schemas/software-metadata-schema.yaml).

### 4.2 metadata.yaml

**Required in every software listing:**

| Field | Notes |
|---|---|
| `apiVersion` / `kind` | `sovereign-catalog.io/v1alpha1` / `SoftwareListing` |
| `metadata.companyRef` | `companies/<your-slug>` (Track A) or `companies/open-source` (Track B) |
| `metadata.vendor`, `metadata.product`, `metadata.version` | Display values. `metadata.version` should match the folder. |
| `metadata.shortDescription`, `fullDescription`, `sovereignCoreRelevance` | Listing text |
| `metadata.category` | A valid `softwareCategory` value (for example `database`, `security`, `ai`) |
| `metadata.industries`, `intendedUsers` | Target audience |
| `metadata.lifecycleStatus`, `storefrontVisibility`, `availabilityState` | Lifecycle and visibility. See [`sovereign-catalog.md`](sovereign-catalog.md#asset-lifecycle-states). |
| `spec.architecture.format`, `airgapReady` | Deployment target (`Kubernetes`, `VM`, `BareMetal` or `Operator`) and air-gap declaration |
| `spec.security.podSecurityStandard` | `restricted`, `baseline` or `privileged` |
| `spec.deployment.type`, `repository` | Delivery mechanism (`Helm`, `Operator`, `Kustomize`, `Manifest` or `OLM`) and the location of your chart or operator |
| `spec.jurisdiction.hq` | Required for proprietary products (Track A). Optional for open-source listings with no clear single owner. If the block is present, `hq` is required. |

**Optional, or required only in some cases:**

| Field | Notes |
|---|---|
| `metadata.tags` | Up to 5 keywords. Used as the tags of the BYOP template. |
| `spec.openSource` | Optional block. Track A, if you include it for a proprietary product: `enabled: false` plus the proprietary `license`. Track B: `enabled: true`, an SPDX `license`, `upstreamProject` and `upstreamVersion`. |
| `spec.links` | `productPageUrl` is required when `spec.catalog` is present. `docsUrl` is optional. |
| `spec.catalog` | Import settings for the out-of-the-box broker. See [4.3](#43-the-speccatalog-import-block). |

### 4.3 The spec.catalog import block

`spec.catalog` tells `import.sh` where to fetch your chart and which images to mirror. It is optional in the schema, but a product is only imported into the platform if it is present. It requires the `spec.links` block.

| Field | Required | Description |
|---|---|---|
| `sourceType` | Yes | Where the chart is fetched from: `helm-registry` or `helm-git` |
| `name` | Yes | Product id used to name the generated template (`<name>-<sourceType>`). Use lowercase letters only, with no hyphens (for example `langflowide`, `postgresql`). It must be IAM-safe, so it can differ from the real chart name. |
| `brokerType` | No | `platform` (the out-of-the-box broker) |
| `sourceRepo` | Yes, unless the chart is bundled | Chart repository: `oci://...`, `https://...` or a Git URL. For OCI sources, include the chart version in the URI (for example `oci://registry-1.docker.io/cloudpirates/redis:0.38.0`). |
| `chartName`, `chartVersion` | `https://` repos | The actual Helm chart name and version. `chartName` defaults to `name`. Only used with `https://` repositories. |
| `sourceBranch`, `sourcePath` | `helm-git` | Branch (default `main`) and chart path in the Git repository. Not needed if the chart is bundled in a `chart/` folder in the product folder (next to the version folders), which `import.sh` uses directly. |
| `targetType` | No | Where the chart is delivered: `helm-registry` (platform Quay) or `helm-git` (GitOps repo). Defaults to `sourceType`. |
| `images[]` | Recommended | Pairs of `source` and `destination`. Images are mirrored to `<platform-quay>/sovcloud/<registry>-mirror/<path>`, where `<registry>` and `<path>` come from `destination`. List **every** image the chart can run, including sidecars and bundled sub-charts. |

`import.sh` builds the BYOPTemplate from `metadata.yaml` as follows:

| BYOPTemplate field | Source in `metadata.yaml` |
|---|---|
| `displayName` | `metadata.product` |
| `description` | `metadata.shortDescription` |
| `category` | `metadata.category` |
| `tags` | `metadata.tags` (optional) |
| `supportUrl` | `spec.links.docsUrl`, falling back to `spec.links.productPageUrl` |
| `marketingUrl` | `spec.links.productPageUrl` |
| chart source, version, images | `spec.catalog.*` |
| `registrationSchema` | `schema.json` in the same version folder |

Differences you will see between the tracks in practice:

- **Open-source** listings point `sourceRepo` at a community or vendor-neutral Helm chart (for example CloudPirates or `imio`) and list the upstream images the chart runs, such as `docker.io/library/redis:8.10.2`.
- **Company** listings that add `spec.catalog` would point `sourceRepo` at the company's own chart registry (for example `icr.io`) and list the company's own images.

### 4.4 schema.json

`schema.json` defines the parameters a user supplies when provisioning an instance. It is a JSON Schema (draft-07) object, base64-encoded by `import.sh` into the template's `registrationSchema`. Follow the existing schemas under `components/software/open-source/*/v*/schema.json` as examples. Typical conventions:

- Include `clusterTarget` and `namespace` as required properties.
- Include `instanceName` where the chart uses a Helm release name.
- Use the chart's own value paths as property names (for example `auth.existingSecret`, `resources.limits.memory`), and add `description`, `default`, `enum` and `pattern` constraints.
- Prefer referencing an existing Kubernetes Secret over accepting a plaintext password. Never commit real credentials.
- Expose `global.imageRegistry` (or the chart's equivalent) so air-gapped installs can redirect images to the platform registry.

### 4.5 Sovereign Core extension (optional)

Company products that support one-click deployment through Sovereign Core can add an overlay next to the version folders:

```
components/software/<company-slug>/<product>/sovereigncore_ext/helm/values-mapping.yaml
```

It is a `SovereignCoreHelmMapping` that maps platform-provided values (storage class, TLS secret, tenant namespace, vault, image registry) into the product's value schema, plus node selectors and tolerations. It can be added in a follow-up PR. The detailed specification is still **TBD** (see [`proposing-a-component.md`](proposing-a-component.md#sovereign-core-extension-software-only-optional) and `schemas/sovereigncore-helm-mapping-schema.yaml`).

---

## 5. Implement the Sovereign Core Integration

This is the core technical work. Your integration requirements depend on your **deployment model**.

### 5.1 Choose Your Deployment Model

Even if your application supports a multi-tenant model, the recommended deployment approach is ultimately up to you as the software provider. Consider your architecture, operational complexity and customer requirements when choosing. Open-source database and messaging products in the catalog today are single-tenant: one instance is deployed per request.

```mermaid
flowchart LR
    Q{"How does your software<br/>serve multiple tenants?"}
    Q -- "One shared installation<br/>serves all tenants" --> MT["Multi-Tenant Service<br/>Installed once in Tenant 0<br/>space; each customer maps<br/>to a logical tenant/instance"]
    Q -- "A dedicated installation<br/>per tenant" --> ST["Single-Tenant Service<br/>Deployed into each<br/>tenant's own cluster"]
```

### 5.2 Single-Tenant Service Integration

A dedicated, isolated copy of your software is deployed **per tenant** into that tenant's own Kubernetes cluster.

**Key steps:**

1. Use the **out-of-the-box BYOP broker** (preferred for standard Helm deployments) or implement a **custom broker** if you need special provisioning logic.
2. The broker delivers your chart through the platform (the platform Quay registry for `helm-registry`, or a GitOps repository for `helm-git`) and ArgoCD deploys it into the tenant-specific cluster.

```mermaid
sequenceDiagram
    participant MSP as MSP Administrator
    participant Catalog as Sovereign Core Catalog
    participant BYOP as BYOP Broker (ArgoCD)
    participant TenantNS as Tenant Cluster

    MSP->>Catalog: Enable service for Tenant X
    Catalog->>BYOP: Trigger provisioning
    BYOP->>TenantNS: Deploy software via GitOps
    TenantNS-->>BYOP: Deployment complete
    BYOP-->>MSP: Tenant X has a dedicated instance
```

### 5.3 Multi-Tenant Service Integration

Your software is installed **once** into "Tenant 0" resources (VMs, Kubernetes, or a mix). Each end-customer tenant maps to a logical service instance within that shared installation. This model applies to company products.

**Key steps:**

1. **Automate installation to Tenant 0.** Use the BYOP process to deploy the shared service infrastructure. This step is optional but strongly recommended.
2. **Implement a Service Broker.** When a service provider provisions a new tenant, the broker is called to create a tenant/service-instance mapping inside your software. Follow the Open Service Broker API specification.

```mermaid
sequenceDiagram
    participant MSP as Service provider Administrator
    participant Catalog as Sovereign Core Catalog
    participant BYOP as BYOP Broker (ArgoCD)
    participant SB as Your Service Broker
    participant SW as Your Software<br/>(Tenant 0)

    MSP->>Catalog: Enable service for a tenant
    Catalog->>BYOP: Trigger provisioning
    BYOP->>SB: PUT /v2/service_instances/{id}
    SB->>SW: Create tenant/instance mapping
    SW-->>SB: 201 Created
    SB-->>BYOP: Provisioning complete
    BYOP-->>MSP: Tenant has access
```

### 5.4 Broker Implementation Options

There are two paths for the broker component. Choose based on your deployment model and how much control you need over provisioning.

```mermaid
flowchart TD
    B{Which broker<br/>approach?}
    B -->|Helm-based<br/>single-tenant| OotB["Out-of-the-box BYOP Broker<br/>(available v1.2+)"]
    B -->|Full control<br/>of provisioning| Custom["Custom Broker<br/>(any release)"]

    OotB --> Note1["Zero broker code to write.<br/>Point it at your Helm chart<br/>and configure parameters."]
    Custom --> Note2["Implement the OSB API<br/>from scratch. Full control<br/>over every provisioning step."]
```

#### Option 1: Out-of-the-box BYOP broker _(v1.2+, recommended for single-tenant Helm workloads)_

The platform ships a built-in broker starting in **v1.2**. If your software is packaged as a Helm chart, this is the fastest path to integration, with no broker code required.

- Supports Helm-based single-tenant deployments out of the box (`brokerType: platform`)
- Driven by configuration: the `spec.catalog` block and `schema.json` described in [Section 4](#4-prepare-your-listing-files)
- **This is the path used by all open-source listings (Track B).**
- Operator-based workloads (for example watsonx.ai, which is currently listed with `deployment.type: Operator` and no `spec.catalog`) are not yet covered. More capabilities are planned in upcoming releases.

#### Option 2: Custom broker _(any release)_

Build your own broker when you need complete control over provisioning logic, automation or the end-user service experience.

- Implement the OSB API (`/v2/catalog`, `/v2/service_instances`, `/v2/service_bindings`)
- Full flexibility: call any API, run any automation, integrate with your own backend systems
- Required for multi-tenant services that need custom tenant/instance lifecycle management
- Typically used by company products (Track A) only

---

## 6. Meet the Security Bar

Security is a **mandatory gate**, not optional.

- Target **zero critical or high vulnerabilities** (CVEs) in all container images and dependencies.
- All images must come from a trusted registry (for example `registry.redhat.io`).
  - **Company products:** use images that you build, scan and publish in your own registry.
  - **Open-source products:** every image listed in `spec.catalog.images` is mirrored from its upstream registry into the platform registry on import. List every image, pin explicit tags, and scan them before submission.
- Follow IBM secure-by-default standards: no hardcoded secrets, non-root containers, TLS 1.2+ everywhere.
- Run automated vulnerability scans as part of your CI/CD pipeline before submission.
- Keep the listing's `spec.security` block (`podSecurityStandard`, `readOnlyRootFilesystem`, `requiresClusterAdmin`, `kmsIntegration`) accurate for the chart you reference.
- For `airgapReady: true`, keep `dependencyEndpoints` empty (or redirectable) and make sure all images are listed so they can be mirrored.

---

## 7. Validate and Submit Your Pull Request

To appear in the catalog and become available in the Sovereign Core Catalog, you must submit a **pull request** (PR) to the [public GitHub repository](https://github.com/IBM/sovereign-core-catalog). For the general format, see the [proposing a component guide](proposing-a-component.md).

**Before you open the PR:**

1. **Track A only:** make sure your company profile (`companies/<slug>/profile.yaml`) is already merged. Track B uses the existing `companies/open-source` profile.
2. Create a branch named `add/software/<company-slug>/<product>` (use `open-source` as the slug for Track B).
3. Add your `metadata.yaml` (and `schema.json` if you use `spec.catalog`) under the version folder.
4. Run the local validation (one-time setup is in [PR validation](pr-validation.md#set-up-pre-commit-on-your-machine-once)):

   ```bash
   pre-commit run --all-files
   ```

   Besides lint, format and secret checks, it validates every file against its schema in `schemas/` (required fields, `apiVersion`, `companyRef` format, headquarters country values and the enum values for `lifecycleStatus`, `storefrontVisibility` and `availabilityState`). It also checks that every `companyRef` has a profile and that `schema.json` exists, is non-empty and is valid JSON when `spec.catalog` is present.
5. **Optional dry run of the import (listings with `spec.catalog`).** Copy `scripts/import.env.example` to `scripts/import.env`. Set `EXT_CATALOG_REPO` and `EXT_CATALOG_BRANCH` to your fork and branch, and set `EXT_CATALOG_PREFIX` to the folder that contains your product (for example `components/software/open-source`). The Quay credentials can be placeholders for a dry run. Then run:

   ```bash
   ./scripts/import.sh --dry-run <product> [vX.X.X]
   ```

   This clones your product folder, pulls the chart, and prints every mutating command and the generated BYOPTemplate without applying anything. It requires `git`, `helm`, `skopeo`, `oc`, `yq` and `base64` on your machine.

**Your PR should contain:**

- **Software listing:** `metadata.yaml` with the product name, version, category, description, links and technical metadata (air-gap support, architecture, storage and security posture)
- **Import artefacts, if you use `spec.catalog`:** `schema.json` next to `metadata.yaml`
- **Optional:** `sovereigncore_ext/helm/values-mapping.yaml` (can be added in a follow-up PR)

A Track A company profile goes in a separate, earlier PR. It requires `metadata.slug`, `metadata.displayName`, `spec.jurisdiction.corporateHQ` and `spec.contact.website`. Logo, description, partner email and certifications are optional.

**PR conventions:**

- Title: `[New Listing] Software: <Company or Open Source> - <Product> <vX.X.X>`
- One component per PR. Do not bundle unrelated listings.
- Complete the checklist in the PR template.
- CI validates every `metadata.yaml`, `profile.yaml` and `values-mapping.yaml` against its JSON schema. For open-source listings it also checks that `schema.json` is present, non-empty and valid JSON. After CI passes, an IBM reviewer checks jurisdiction, sovereignty claims and completeness. Address all review comments on the same branch.
- Set `lifecycleStatus` according to the [asset lifecycle states](sovereign-catalog.md#asset-lifecycle-states). A listing becomes `approved` (public and deployable) only after CI passes and an IBM reviewer merges the PR.

---

## 8. Optional Enhancements

These are not required for initial listing, but we strongly recommend them to deliver a complete managed-service experience.

| Enhancement | Why it matters |
|---|---|
| **Metering Interface** | Enables usage-based billing and chargeback reporting for MSPs and their tenants. |
| **Sovereign Core IAM Integration** | Single sign-on and RBAC using the platform identity provider, which removes the need for a separate user directory. |
| **Logging and Metrics** | Integrate with the platform's log aggregation and metrics stack so MSPs can monitor your service alongside the rest of their platform. |

---

## 9. Future Capability

> **Application Compliance Declaration and Continuous Automated Compliance.** A forthcoming capability that will allow software teams to declare their compliance posture and have it continuously verified within the Sovereign Core platform. Stay tuned.

---

## 10. Roles and Responsibilities (RACI)

Understanding who is responsible for each aspect of onboarding and ongoing operation keeps teams aligned and avoids gaps after go-live.

| Responsibility | BYOP software provider | IBM Sovereign Core team | Sovereign Core customer |
|---|---|---|---|
| Design, define and implement software integration with Sovereign Core | Responsible | Supportive | None |
| Keep the listing (`metadata.yaml`, `schema.json`, chart reference, image list) accurate and up to date | Responsible | Reviews and merges | None |
| Provide technical support to Sovereign Core customers using the BYOP software | Responsible (company products) | None | None |
| Maintain and support custom broker and deployment code (when a non-OOTB broker is used) | Responsible | None | None |
| Provide technical support to BYOP software providers on Sovereign Core integration topics | Consulted | Responsible | None |
| Leverage the BYOP software to further refine, tailor and deliver the service to tenants/customers | None | None | Responsible |

> **Open-source products:** there is no vendor to provide product support. The contributor who submits the listing is responsible for keeping it current (chart version, images, declared posture), and customers rely on the upstream community for product support.
