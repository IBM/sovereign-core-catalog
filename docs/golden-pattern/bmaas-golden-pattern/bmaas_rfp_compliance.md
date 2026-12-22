# BMaaS Golden Pattern: RFP Compliance Matrix

## Swiss Government Cloud (25002) 609, Lot 3, Appendix 60, Private cloud on premises

> **Audience:** Sovereign Core architects, the BMaaS design team and the bid team.
>
> **Goal:** Map every requirement in the RFP that touches Bare Metal as a Service to the BMaaS golden pattern documents, state whether the design meets it, and list what must change.

`Documents assessed: bmaas_golden_pattern.md, bmaas_case_os_iso.md, bmaas_case_no_os.md, bmaas_case_gpu_storage.md. Source of requirements: 25002-3_Appendix-60_Lot-3_Specifications_EN.pdf (46 pages, template version 08.12.2025).`

---

## Table of Contents

1. [Scope and Method](#1-scope-and-method)
2. [Summary](#2-summary)
3. [The Direct Requirement: Section 3.4.1.2](#3-the-direct-requirement-section-3412)
4. [Requirements Inherited by Bare Metal](#4-requirements-inherited-by-bare-metal)
5. [Sizing and Service Level References](#5-sizing-and-service-level-references)
6. [Changes Required in the Documents](#6-changes-required-in-the-documents)
7. [Open Items](#7-open-items)
8. [References](#8-references)

---

## 1. Scope and Method

Appendix 60 contains **one clause written for bare metal**: section 3.4.1.2. Bare metal is also listed as a mandatory technology area in Table 1 (section 3.2), and sized in Tables 6, 7, 10 and 11. Many cross-cutting sections apply to every cloud service, so they apply to BMaaS too. Section 4 covers those.

Status values describe the **design on paper**. Nothing in BMaaS is implemented yet, so "Met" never means "tested".

| Status | Meaning |
| --- | --- |
| **Met** | The documents describe a mechanism that satisfies the clause. |
| **Partial** | The documents cover part of the clause. The rest is named. |
| **Gap** | The documents contradict the clause or cannot satisfy it as written. |
| **Silent** | The documents do not mention the topic. A statement is needed. |
| **Platform** | Owned by Sovereign Core or the deployment, not by the BMaaS service. Reference only. |
| **N/A** | The clause does not apply to bare metal. |

> **Important limits of this review**
>
> * Appendix 60 only *refers* to the numbered requirements (EC, EC-E, TS, AC). Those are in **Appendix 63** (requirements catalogue, bid phase) and **Appendix 62**. Neither was available. **[GAP]** The matrix is therefore keyed to Appendix 60 section numbers, not to TS numbers.
> * The performance parameters and acceptance tests for section 3.4.1 are in **Appendix 68**. It was not available. **[GAP]**
> * Service levels, credits and maintenance windows are in **Appendix 72**. It was not available.

---

## 2. Summary

| Result | Count | Clauses |
| --- | --- | --- |
| **Gap** | 5 | 3.4.1.2 b), 3.4.1.1 b), 3.4.11.1 a), 3.4.19 c), 3.4.17.1 a) |
| **Silent** | 14 | 3.4.1.1 a), 3.4.1.1 c), 3.4.1.8 c), 3.4.7, 3.4.10 a), 3.4.10 c), 3.4.11.2 to 3.4.11.5, 3.4.13.1 a), 3.4.13.1 c), 3.4.17.1 d) e), 3.4.18, 3.4.19 a) b) |
| **Partial** | 23 | Most of 3.4.3 to 3.4.5, 3.4.6, 3.4.8 d), 3.4.10 b), 3.4.12 e), 3.4.13.3, 3.4.14, 3.4.17.2 c) |
| **Met** | 6 | 3.4.1.13 c), 3.4.3 b), 3.4.3 c), 3.4.3 f), 3.4.8 a), 3.4.14 a) |
| **Platform, N/A** | 3 | 3.4.13.2, 3.4.13.4, 3.4.1.1 f) g) |

Counts are table rows. A row can cover several sub-clauses. "Met" means the design describes a mechanism. It does not mean tested. Clause 3.4.8 a) depends on open question 4.

Three findings decide whether BMaaS can be offered against this RFP:

1. **The OS outcome does not install an OS.** The only ISO is an RHCOS live ISO that runs from memory and writes nothing to disk ([OS ISO case, §2.1](bmaas_case_os_iso.md#21-what-live-iso-means)). Section 3.4.1.2 b) asks for **automated OS installation from a defined image**, and 3.4.1.1 b) lists **Windows Server, SUSE and Red Hat** as the minimum set. Both are **Gap**.
2. **Disposal is not designed.** Section 3.4.18 requires that data carriers never leave the data centre and are handed over for physical destruction. The removal flow stops at disk cleaning. This is **Silent**, but it is as serious as a gap. The cleaning route is also still open (open question 3). The RFP asks for no-recovery deletion only on the edge (3.4.12 e), which still sets the expectation.
3. **The `delegated` BMC access mode breaks the identity rule.** It creates a local account on the BMC, and 3.4.11.1 a) allows identities only from the federal IAM. **Gap.**

---

## 3. The Direct Requirement: Section 3.4.1.2

The clause reads, in the RFP's words:

> **3.4.1.2 Bare metal.** a) Bare metal servers are provisioned, managed and decommissioned using the same mechanisms (API, self-service portal) as virtual compute resources. b) Provisioning includes automated OS installation from a defined image. The requirements for operating systems and hardening under 3.4.1.1 a) to c) apply accordingly.

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.1.2 a) | Same mechanisms (API, self-service portal) as virtual compute, for provision, manage and decommission | **Partial** | Requests enter through the Common Service Broker and a wizard ([main pattern §7.4](bmaas_golden_pattern.md#74-the-wizard)). The request resource is **[PROPOSED]**. Add, query and remove are covered ([§8](bmaas_golden_pattern.md#8-step-5--lifecycle-add-query-remove)). | State that BMaaS and the virtual compute service share the broker, the roles and the portal. The virtual compute service is not described in these documents. **[VERIFY]** |
| 3.4.1.2 b) | Provisioning includes **automated OS installation** from a defined image. Hardening and OS list apply. | **Gap** | The only OS outcome is an RHCOS **live ISO** that runs from memory and writes nothing to disk ([OS ISO case §2.1](bmaas_case_os_iso.md#21-what-live-iso-means)). The no-OS plan leaves installation to the tenant. | See the options below. |

### 3.1 Options to Close the Gap on 3.4.1.2 b)

None of these is decided. All are **[PROPOSED]**.

| Option | How it works | Meets b)? | Cost |
| --- | --- | --- | --- |
| **1. Install-to-disk plan** | Boot the ACM-served ISO, then write RHCOS to the root disk with the installer that ships in the image. Needs `rootDeviceHints` and an ignition payload. | Yes, for RHCOS only | Uses the ACM layer. **[VERIFY]** how the Assisted agent installs a non-cluster host. |
| **2. Image deploy** | Set `spec.image` to a qcow2 or raw image and write it to disk through Metal3. | Yes, for any image | Leaves the ACM layer. This is a Metal3 route, like route B for BIOS. Needs the OS image catalog. |
| **3. Tenant installs** | Keep the no-OS plan. The tenant brings its own installer. | No, the platform does not automate it | No work. Does not satisfy b). |

Option 1 keeps the pattern on the ACM layer and fits RHEL-family images. Windows Server and SUSE need option 2 or a separate installer path.

---

## 4. Requirements Inherited by Bare Metal

Appendix 60 states bare metal is one of the cloud services, so the cross-cutting sections apply. Only clauses that bear on a bare metal machine or on the BMaaS service are listed. Clauses for databases, brokers, backup and AI platform services are out of scope and omitted.

### 4.1 Operating Systems (3.4.1.1)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.1.1 a) | OS images hardened to a recognised standard (CIS, DISA STIG or equivalent) | **Silent** | No document mentions hardening. | Name the standard per ISO in the catalog. State who hardens and who attests. |
| 3.4.1.1 b) | Windows Server, SUSE and Red Hat available as a minimum | **Gap** | RHCOS only. RHEL and other Linux are future work. Windows is out of scope ([OS ISO case §4](bmaas_case_os_iso.md#4-step-1--publish-the-iso-catalog)). | Plan the three families and say which install route each needs. RHCOS alone does not meet this clause. |
| 3.4.1.1 c) | Current, supported OS versions | **Silent** | The ISO list has a version per entry but no refresh rule. | Add a version refresh and retirement rule to the ISO catalog step. |
| 3.4.1.1 d) | Bring your own licence (BYOL) | **Partial** | The no-OS plan lets the tenant install its own licensed OS. | State BYOL explicitly for no-OS and for any licensed ISO. |
| 3.4.1.1 e) | Tenant may add its own software agents (for example a vulnerability scanner) to OS images | **Partial** | The ISO catalog is provider-controlled, and the tenant never supplies a URL. First-boot configuration is inside the ISO. | Add a documented way to inject an agent, or state that the no-OS plan is the route. |
| 3.4.1.1 f), g) | VM export and import formats | **N/A** | Applies to virtual machines. | None. |

### 4.2 Network (3.4.1.8, 3.4.9)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.1.8 a) | Virtual networks created and managed by the requesting office (software-defined) | **Partial** | The tenant picks a network profile (VLAN or VRF, address pool, gateway, DNS) from those the provider published for the account. The tenant does not type a CIDR ([pattern §7.5](bmaas_golden_pattern.md#75-tenant-networks)). `NMStateConfig` sets host addressing ([GPU and storage case §7](bmaas_case_gpu_storage.md#7-step-4--define-the-network)). Bare metal has no overlay. | State that host networking is VLAN based and set by the provider, and say what the tenant may change. |
| 3.4.1.8 b) | Segmentation and isolation between tenants | **Partial** | Tenant, BMC and provisioning networks are kept apart. The Sovereign Core flow is flat today. The pattern proposes one VLAN or VRF per account with default deny ([pattern §7.5](bmaas_golden_pattern.md#75-tenant-networks)), and the switch programming is an open item. | Specify one VLAN or VRF per tenant instance, and a default-deny rule between them. |
| 3.4.1.8 c), 3.4.9 d) | IPv4 and IPv6, dual-stack | **Silent** | Address pools are IPv4 in every example. | State dual-stack support for `NMStateConfig` and the machine network. **[VERIFY]** BMC and ISO server support. |

### 4.3 Management Platform and Roles (3.4.2 to 3.4.5, 3.4.14)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.2 h) | Provider administrators have no access to tenant application data | **Partial** | The service-mediated model keeps the BMC with the provider. A BMC console can show a tenant machine's screen. | Say which BMC rights provider staff hold, and route them through PAM (see §4.5). |
| 3.4.3 a) | Central web interface and APIs with role-based access | **Partial** | The wizard and three IAM roles are defined. The API is the **[PROPOSED]** request resource. | Publish the API as part of the pattern, not only the CRD. |
| 3.4.3 b) | Approved service catalogue. Unapproved services are neither visible nor bookable. | **Met** | The provider publishes plans, and the tenant selects only from them ([§7.4](bmaas_golden_pattern.md#74-the-wizard)). | None. |
| 3.4.3 c) | Real-time operational status | **Met** | One status surface per instance, with a health gate ([§8.2](bmaas_golden_pattern.md#82-query)). | None. |
| 3.4.3 d) | Quotas or limits per tenant | **Partial** | `count` is limited to 1 to 8 per request. There is no per-tenant ceiling. | Add a per-tenant quota on machines and on GPU hosts. |
| 3.4.3 e), 3.4.8 c) | Consumption and cost per tenant, machine-retrievable, updated daily | **Partial** | Metering starts at Ready and stops at removal. The record format and the API are not defined. | Define the metering record and an API to read it. |
| 3.4.3 f) | Users provision and deprovision in their landing zone without platform admin rights, with templates | **Met** | The tenant owner creates role bindings. Plans act as templates. | None. |
| 3.4.4 a) | Infrastructure as code at all levels | **Partial** | The request and all host objects are declarative. The request resource is **[PROPOSED]**. | Confirm the request resource is applied from Git and not only from the wizard. |
| 3.4.5 a) | Every function in the portal is also in a documented API | **Partial** | As 3.4.3 a). | As 3.4.3 a). |
| 3.4.5 b) | Assets retrievable by API with tags, assignable to landing zones and cost parameters | **Partial** | Hosts carry `serviceInstanceId`, `hostClass` and `flowId` labels. There is no landing zone or cost label. | Add landing zone and cost centre labels to the host label set ([§9.3](bmaas_golden_pattern.md#93-labels-used-by-the-service)). |
| 3.4.5 c) | Last 12 months of provisioning, operation and decommissioning available as audit evidence | **Partial** | Removal evidence is issued at close. There is no retention or query rule. | Define the evidence record, a 12 month retention, and the interface. |
| 3.4.14 a) | Roles on assets and asset groups | **Met** | `BMAAS_ADMIN`, `BMAAS_OPERATOR` and `BMAAS_VIEWER` bind per instance ([§7.3](bmaas_golden_pattern.md#73-iam-roles)). Role names are **[PROPOSED]**. | None. |
| 3.4.14 b) | Permissions for create, delete, start, stop, restart and snapshot or backup | **Partial** | Request, remove, power on, power off and reboot are covered. Snapshot has no bare metal meaning. | State that snapshot and backup do not apply, and offer the retention window instead. |
| 3.4.14 c), g), h) | Self-service roles in UI and API, tag-based permissions, auditable role assignments | **Partial** | Role bindings are made in the tenant UI. Tags and audit are not described. | Add the API path, tag scope and the audit query. |

---

### 4.4 Isolation of the Private Cloud and Updates (3.4.10, 3.4.7)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.10 a) | Everything runs isolated from untrusted networks, including indirect paths such as management, telemetry and licensing channels | **Silent** | The documents never mention an air gap. BMCs from some vendors have call-home or support-assist features. | State that BMC call-home and telemetry are disabled in the host class baseline. **[VERIFY]** per vendor. |
| 3.4.10 b) | Software, firmware, microcode and images enter only through the defined transfer process, with signature checks and release by the requesting office | **Partial** | ISOs are hosted on the Landing Zone HTTP server, which fits the internal distribution step (3.4.10 b vi). The documents do not describe how an ISO or a firmware package gets there. `HostFirmwareComponents` pulls firmware from a URL ([GPU and storage case §5](bmaas_case_gpu_storage.md#5-step-2--apply-a-gpu-bios-profile)). | Add the transfer steps to the ISO catalog step and to the firmware profile step. A firmware or ISO entry is published only after release. |
| 3.4.10 c) | Retrieval, verification and deployment are done by different people | **Silent** | Not mentioned. | Add the separation of duties to the catalog publishing step. |
| 3.4.7 a), b) | Patching does not interrupt operations outside maintenance windows, and windows are announced | **Silent** | BIOS and firmware changes need a restart (`biosProfile` change is "Restart"). No maintenance window is defined. | Add maintenance windows to the plan text. State that a firmware change on an allocated host is scheduled with the tenant. |

### 4.5 Identity, Privileged Access and Encryption (3.4.11, 3.4.13)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.11.1 a), 3.4.14 f) | Identities come only from the federal IAM. No local user stores. | **Gap** | The `delegated` BMC access mode creates a **scoped account on the BMC** for the tenant ([no-OS case §5](bmaas_case_no_os.md)). That is a local identity on a platform component. Tenant roles use Account IAM, which is fine. | Remove `delegated` from the stage 1 plans, or make it unavailable in a deployment that enforces this RFP. Keep `service-mediated` only. |
| 3.4.11.5, 3.4.13 c) | Administrative access to the cloud solution and to all IaaS and PaaS resources only through the requesting office's PAM, fully logged | **Silent** | The BMC password lives in the platform secret store. Provider staff access to the BMC is not described. | State that human BMC access goes through PAM. State that the service uses a service credential with no interactive login. |
| 3.4.11.4, 3.4.13.1 a) | Keys from the requesting office's HSM (HYOK) | **Silent** | BMC secrets and `userData` are Kubernetes Secrets. No key custody statement. | State that Secret encryption uses the platform key hierarchy and the HSM integration (Platform). |
| 3.4.11.3 | Only certificates from the Swiss Government PKI | **Silent** | ISO is served over HTTPS and the BMC over HTTPS. The certificate source is not stated. | Add a statement for the ISO server and for BMC certificates. **[VERIFY]** BMC certificate replacement. |
| 3.4.13.1 c) | TLS 1.3 minimum for all communication, including service to service | **Silent** | HTTPS is used throughout. The version is not stated. | **[VERIFY]** BMC Redfish and virtual media support for TLS 1.3. Many BMCs stop at 1.2. If so, this is a hardware class requirement. |
| 3.4.13.2 a), c), d) | Federation by SAML or OIDC, MFA, time-limited credentials | **Platform** | Account IAM carries this for the tenant UI. | None for the service. |
| 3.4.13.4 | Cryptographic agility and post-quantum readiness | **Platform** | Not specific to BMaaS. BMC firmware algorithms are a vendor matter. | Add the BMC to the cryptographic inventory (3.4.13.4 f). |

### 4.6 Logging and Monitoring (3.4.11.2, 3.4.13.3, 3.4.6)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.11.2, 3.4.13.3 c) | Forward logs to the central collection point (Syslog over TLS). Log access attempts, configuration changes, use of admin rights and key events. | **Silent** | `flowId` ties a request to its objects. Removal evidence is issued. No log forwarding or event list. | List the events the service logs. Forward BMC event logs (Redfish `LogServices`) and the service audit log. |
| 3.4.13.3 b) | Entries carry date, time, event details and traceability. Tamper-proof. | **Partial** | `flowId` gives traceability. | Add the entry attributes and a tamper-proof store. |
| 3.4.1.10 b), 3.4.6 a) | Logs and metrics by web interface and API. CPU and memory utilisation. Guest OS metrics. | **Partial** | The query step shows power, health, hardware summary and BIOS drift. It shows **no CPU or memory utilisation**. A machine running RHCOS live or no OS has no agent. | Say that utilisation comes from an in-OS agent that the tenant installs (3.4.1.1 e) or from Redfish telemetry **[VERIFY]**. |
| 3.4.1.10 e) | Logs and metrics are accessible only to the requesting office | **Partial** | Roles scope status by instance. | State that tenant logs are scoped per instance. |

### 4.7 Decommissioning and Destruction of Data Carriers (3.4.18, 3.4.12)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.18 | Data carriers never leave the data centre. At end of use, on dismantling, in the normal life cycle and on maintenance they are handed to the requesting office for physical destruction. | **Silent** | Removal returns the host to the pool after cleaning. There is no end-of-life, dismantling or part replacement path for disks. | Add a disk life cycle step: a failed or retired disk is quarantined, logged and handed over, never returned to the vendor. Add it to the host class definition and to the removal flow. |
| 3.4.12 e) | Edge only: secure deletion with no recovery, for example cryptographic erase | **Partial** | Disk cleaning is `metadata` mode at minimum and does not erase blocks. Secure erase is open ([main pattern §8.3](bmaas_golden_pattern.md#83-remove)). | The clause is for edge, but it sets the standard a bid reviewer will expect. Decide secure erase or cryptographic erase for the server classes. |

### 4.8 Landing Zones, Multi-tenancy and Virtual Cloud Instances (3.4.8, 3.4.19)

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.8 a) | Each consumer gets a fully isolated landing zone | **Met** | Instances are per tenant, with a tenant `InfraEnv` per instance **[PROPOSED]** and per-instance role bindings. Depends on open question 4. | Keep open question 4 open. |
| 3.4.8 d) | Landing zone pre-configurable: monitoring, charging, security, secrets, IAM, policy, service use, backup, network | **Partial** | The provider wizard covers host classes, ISO list, network and plans. Charging, secrets and policy are not covered. | Add the missing elements to the provider wizard table. |
| 3.4.19 a), b) | At least 30 parallel virtual cloud instances, each with its own management plane | **Silent** | The BMaaS service has one pool and one broker. Instance boundaries are not discussed. | State how a host pool maps to a virtual cloud instance, and whether the service runs once per instance. |
| 3.4.19 c) | Dedicated L3 routing domain per instance. **Overlapping IP spaces between instances are permitted.** | **Gap** | The documents reject a tenant range that overlaps a deployed range, copying the CaaS rule ([GPU and storage case §7](bmaas_case_gpu_storage.md#7-step-4--define-the-network)). Across instances that rule would block what the RFP permits. | Scope the overlap check to one routing domain. Say that the range check is per instance. |
| 3.4.19 d) | Admin rights never cross instances. Own IAM realm. | **Partial** | Roles are per instance. | State the IAM realm per virtual cloud instance. |

### 4.9 GPU and AI Hosts (3.4.1.13, 3.4.17)

Section 3.4.17 is the AI platform requirement. BMaaS is not the AI service, but a GPU host class is the hardware underneath it, so the infrastructure clauses matter.

| Clause | Requirement | Status | What the documents say | Required action |
| --- | --- | --- | --- | --- |
| 3.4.1.13 c) | GPU resources for training and inference | **Met** | The GPU and storage case counts and identifies GPUs without a driver and applies GPU BIOS profiles. | None. |
| 3.4.17.1 a) | 8-way NVIDIA HGX baseboard (H200, B200 or B300) or equivalent, with at least 900 GB/s GPU-to-GPU bandwidth | **Gap** | The only illustrative class is `gpu-4x` with four GPUs ([main pattern §4.1](bmaas_golden_pattern.md#41-define-host-classes)). It is an **[ASSUMPTION]** and does not match 8-way HGX. | Replace the illustrative class with an 8-GPU class once open question 7 is answered. See section 5. |
| 3.4.17.2 c) | Isolation down to the compute resource, for example GPU slicing | **Partial** | MIG needs a driver. A no-OS or RHCOS live host has none. GPU hosts are out of scope for tenant clusters today. | State that GPU slicing is a tenant OS task for bare metal, and a CaaS task for cluster nodes. |
| 3.4.17.1 d), e) | Multi-tenant GPU network with isolation and east-west bandwidth | **Silent** | The documents separate BMC, provisioning and tenant networks. The GPU fabric is not mentioned. | Add the GPU fabric to the host class definition. It is outside the ACM layer. **[VERIFY]** |

---

## 5. Sizing and Service Level References

Appendix 60 gives bare metal sizes. They are the only hard numbers available for the host table that open question 7 asks about.

| Source | Bare metal CPU cores | RAM (GB) | Storage (GB) |
| --- | --- | --- | --- |
| BM03, initial infrastructure for four years (Table 7) | 720 | 15,000 | 30,000 |
| OP02, one increment, VM and container variant (Table 11) | 90 | 1,900 | 3,800 |

| Source | CPU cores | RAM (GB) | Local storage (GB) | GPUs | GPU RAM (GB) |
| --- | --- | --- | --- | --- | --- |
| OP02, one increment, AI variant (Table 12) | 240 | 2,944 | 72,000 | 16 | 2,256 |

Two readings follow from these numbers. They are **[ASSUMPTION]**, not statements in the RFP:

* The AI increment is 16 GPUs with 2,256 GB of GPU memory. That is about 141 GB per GPU. It matches two 8-way HGX nodes with H200 GPUs at roughly 120 cores and 1,470 GB RAM each.
* The bare metal figures are totals, not per host. The RFP gives no host count, so the number of host classes and their sizes is the bidder's decision.

Other values that Appendix 60 delegates to other appendices and that were not available:

| Value | Where it lives |
| --- | --- |
| Gold, Silver and Bronze service levels, credits, maintenance windows | Appendix 72 |
| Hardware replacement time of 2 hours, on-site reaction 120 minutes (Table 16) | Appendix 72 (quoted in 3.4.2) |
| Performance parameters and acceptance tests for bare metal | Appendix 68 |
| Requirement numbers (TS, EC, AC) | Appendices 62 and 63 |

---

## 6. Changes Required in the Documents

Ordered by how much they affect a bid. Nothing here has been applied to the documents yet. The first three need a decision from the platform team.

| # | Change | Documents | Clause | Needs a decision |
| --- | --- | --- | --- | --- |
| 1 | Choose the install route for an automated OS install, and plan the three OS families | OS ISO case, main pattern §6 | 3.4.1.2 b), 3.4.1.1 b) | Yes. Options in §3.1 |
| 2 | Remove or disable the `delegated` BMC access mode | No-OS case, main pattern §7.2 | 3.4.11.1, 3.4.14 f) | Yes |
| 3 | Choose cleaning and erase method, add the disk life cycle (quarantine, hand over, destroy) | Main pattern §8.3, no-OS case, GPU and storage case | 3.4.18, 3.4.12 e) | Yes. Same as open question 3 |
| 4 | Add hardening, version refresh and BYOL statements to the ISO catalog | OS ISO case §4 | 3.4.1.1 a), c), d) | No |
| 5 | Add the transfer process and separation of duties to ISO and firmware publishing | OS ISO case §4, GPU and storage case §5 | 3.4.10 b), c) | No |
| 6 | Scope the IP overlap check to one routing domain. Add IPv6 | GPU and storage case §7, main pattern | 3.4.19 c), 3.4.1.8 c) | No |
| 7 | Add log events, forwarding, audit record and 12 month retention | Main pattern §8 | 3.4.11.2, 3.4.13.3, 3.4.5 c) | No |
| 8 | Add landing zone and cost labels, per-tenant quota, metering record | Main pattern §9.3, §7.2 | 3.4.5 b), 3.4.3 d), e) | No |
| 9 | Add PAM, PKI, TLS 1.3 and BMC call-home statements to the host class baseline | Main pattern §4 | 3.4.11.5, 3.4.11.3, 3.4.13.1 c), 3.4.10 a) | No, with **[VERIFY]** per vendor |
| 10 | Replace `gpu-4x` with an 8-GPU class | Main pattern §4.1, GPU and storage case | 3.4.17.1 a) | Yes. Open question 7 |
| 11 | Add maintenance windows and virtual cloud instance mapping | Main pattern §3, §5 | 3.4.7, 3.4.19 a), b) | Yes, for the instance mapping |

---

## 7. Open Items

The seven open questions in the golden pattern are unchanged. This review adds the following.

| # | Question | Owner |
| --- | --- | --- |
| R1 | Appendices 62, 63, 68 and 72 are needed to map to real TS numbers, acceptance tests and service levels. | Bid team |
| R2 | Which install route (§3.1, option 1, 2 or 3) is adopted for an automated OS install, and which OS families does the first bid commit to? | Platform team |
| R3 | Does the virtual compute service share the broker, portal and roles with BMaaS (3.4.1.2 a)? | Platform team |
| R4 | How does a BMaaS host pool map to a virtual cloud instance (3.4.19)? | Platform team |
| R5 | Do the chosen BMC models support TLS 1.3 and disabled call-home? | Hardware vendor |
| R6 | Where are BMC credentials held, and how does that fit the PAM and HSM clauses? | Security team |

Questions 3 and 7 of the golden pattern now also block clauses 3.4.18 and 3.4.17.1 a).

---

## 8. References

* [Swiss Government Cloud (25002) 609, Lot 3, Appendix 60: Specifications (EN)](../../../25002-3_Appendix-60_Lot-3_Specifications_EN.pdf)
* [BMaaS golden pattern](bmaas_golden_pattern.md)
* [BMaaS OS ISO case](bmaas_case_os_iso.md)
* [BMaaS no-OS case](bmaas_case_no_os.md)
* [BMaaS GPU and storage case](bmaas_case_gpu_storage.md)
* [BMaaS long-form case](bmaas_case.md)
