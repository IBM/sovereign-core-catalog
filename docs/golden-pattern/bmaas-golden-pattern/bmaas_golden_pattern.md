# Bare Metal as a Service Golden Pattern for Sovereign Core

## Case Study: Three Decisions (Hardware, BIOS, OS) and One Provisioning Flow

> **Audience:** Sovereign Core platform engineers building Bare Metal as a Service (BMaaS) as a **core service**, next to Cluster as a Service (CaaS).  
> **Goal:** Provide a practical, step-by-step guide on how to turn registered physical servers into a self-service offering. The guide walks through the three decisions that drive every request: **(1) which hardware, selected and verified through Redfish, (2) BIOS or no BIOS, (3) OS or no OS**, and then through the request, the wizard and the Add, Query and Remove lifecycle.

`Companion cases: this pattern covers what every BMaaS plan shares. The outcome-specific procedures are in three variant cases: [OS ISO](bmaas_case_os_iso.md), [no OS](bmaas_case_no_os.md) and [GPU and storage layers](bmaas_case_gpu_storage.md). The design rationale and the full reasoning are in the long-form paper, bmaas_case.md.`

> **Status: DRAFT for review.** BMaaS is a core Sovereign Core service. It is modelled on CaaS. Items that still need confirmation are marked **[PROPOSED]**, **[ASSUMPTION]** or **[VERIFY]**. Gaps in the platform are marked **[GAP]**. Open questions are collected in [§11](#11-open-items).

---

## Table of Contents

1. [Overview](#1-overview)
2. [Platform Capabilities](#2-platform-capabilities)
3. [What We Are Building](#3-what-we-are-building) (includes [3.6 Relationship to CaaS](#36-relationship-to-caas) and [3.7 Order of Operations](#37-order-of-operations-bmaas-before-caas))
4. [Step 1 — Select Hardware Using Redfish](#4-step-1--select-hardware-using-redfish)
5. [Step 2 — BIOS or No BIOS](#5-step-2--bios-or-no-bios)
6. [Step 3 — OS or No OS](#6-step-3--os-or-no-os)
7. [Step 4 — Define the Request, Roles and Wizard](#7-step-4--define-the-request-roles-and-wizard)
8. [Step 5 — Lifecycle: Add, Query, Remove](#8-step-5--lifecycle-add-query-remove)
9. [Final Configuration Reference](#9-final-configuration-reference)
10. [Checklist Summary](#10-checklist-summary)
11. [Open Items](#11-open-items)
12. [References](#12-references)

---

## 1. Overview

Sovereign Core already turns bare metal into something a tenant can consume. **Cluster as a Service (CaaS)** takes registered machines, asks ACM to boot them from an OpenShift ISO, and builds a tenant cluster. BMaaS is built the same way and starts with the **same first two steps as CaaS**:

1. **Connect to the hardware.** The machine is registered with a Redfish BMC secret and a `BareMetalHost` in the `infraenv` namespace.
2. **Drop in an ISO.** ACM binds the machine to an `InfraEnv`, and the metal operator boots it from that ISO over Redfish virtual media.

BMaaS makes the choices explicit. Three decisions drive every request:

| # | Decision | Options | Section |
| --- | --- | --- | --- |
| 1 | **Which hardware** | A host class, verified over Redfish | [§4](#4-step-1--select-hardware-using-redfish) |
| 2 | **BIOS or no BIOS** | As delivered, portable flags, or a named profile | [§5](#5-step-2--bios-or-no-bios) |
| 3 | **OS or no OS** | None, an OS ISO, or an OpenShift node | [§6](#6-step-3--os-or-no-os) |

The answers decide how the GPU, CPU, storage and network layers are provisioned.

> **Available today:** the only OS ISO is **CoreOS (RHCOS)**. Other operating systems are future work.

BMaaS **calls the same layer CaaS calls: the ACM API.** It does not call the Metal3 API, except for the few settings ACM does not expose (BIOS, RAID, disk cleaning), which are marked **[GAP]**.

---

## 2. Platform Capabilities

Before designing a plan, it helps to understand the layers and what each one owns.

For more information see:

* [Red Hat Sovereign Enclave (`stable` branch, MIT)](https://github.com/rh-ecosystem-edge/enclave/tree/stable)
* [Managing bare metal hosts with Red Hat ACM](https://docs.redhat.com/en/documentation/red_hat_advanced_cluster_management_for_kubernetes/2.15/html/clusters/cluster_mce_overview#cim-intro)
* [Metal3 BareMetalHost API](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [Sovereign Core documentation](https://www.ibm.com/docs/en/sovereign-core/1.2.0)

### 2.1 The Layers: Who Calls What

| Layer | Component | Objects | Written by |
| --- | --- | --- | --- |
| 1. Service | Common Service Broker and the service (CaaS today, BMaaS **[PROPOSED]**) | Service request | Tenant, through the broker |
| 2. ACM API | ACM and MCE with Assisted Installer | `InfraEnv`, `Agent`, `AgentClassification`, `NMStateConfig` | The service |
| 3. Enclave abstraction | Host registration and ISO binding | BMC `Secret`, `BareMetalHost` with the label `infraenvs.agent-install.openshift.io` | Enclave and ACM |
| 4. Metal operator | `baremetal-operator` and Ironic on the Landing Zone | `BareMetalHost`, `HostFirmwareSettings`, `FirmwareSchema` | The layer above. The service only for **[GAP]** items |
| 5. Hardware | Redfish BMC on each server | Systems, Chassis, UpdateService | Ironic. The service for read-only checks |

**The rule: the BMaaS service writes ACM objects.** It touches Metal3 objects only where ACM has no equivalent.

The Landing Zone holds `cloud_infra.yaml`, the metal operator and the HTTP server that serves ISOs. It boots the control plane. The same pieces boot every other machine in the pool:

![Landing Zone, control plane and bare metal pool](images/bmaas-landing-zone-architecture.png)

### 2.2 What the Abstraction Sets on Every Host

Taken from the Enclave source:

* The `BareMetalHost` is created in `infraenv` with the label `infraenvs.agent-install.openshift.io: infraenv`. The label links the host to the ISO of the `InfraEnv`.
* The Assisted Installer BMH controller waits for the ISO URL, then sets `spec.image.url`, `spec.image.format: live-iso` and `spec.online: true`. `live-iso` is already in use on the Landing Zone. It boots from virtual media and writes nothing to disk.
* `inspect.metal3.io: disabled`. Hardware inventory comes from the Assisted agent (`Agent.status.inventory`), not from Metal3.
* `automatedCleaningMode: disabled`.
* The BMC address is `redfish-virtualmedia+https://<bmc>/redfish/v1/Systems/<id>`.

### 2.3 Capability Summary

| Capability | ACM-layer API (service writes) | Gap |
| --- | --- | --- |
| Register a host | BMC `Secret`, `NMStateConfig`, `BareMetalHost` in `infraenv` | No |
| Boot from an ISO | `InfraEnv` plus the BMH label | No |
| Hardware inventory | `Agent.status.inventory` (CPU, memory, disks, `gpus`) | No |
| Host classification | `AgentClassification` | No |
| OS ISO catalog | `AgentServiceConfig.spec.osImages`, `ClusterImageSet` | No |
| Host network | `NMStateConfig` | No |
| Power control | BMH `spec.online` (no separate ACM power API **[VERIFY]**) | Partial |
| BIOS, firmware versions | None | **[GAP]** |
| RAID | None | **[GAP]** |
| Disk cleaning, secure erase | None | **[GAP]** |
| Out-of-band verification | Redfish read-only calls | Direct |

---

## 3. What We Are Building

A tenant requests bare metal and the platform provisions it to a **plan**: a named, supported combination of the three decisions, offered as a preset in the wizard.

There are two audiences, as with CaaS. The **service provider** (the MSP) enables the service and publishes host classes, the OS ISO list and the network ranges. The **tenant** requests machines from what the provider published.

### 3.1 Components Involved

| Component | Role |
| --- | --- |
| **Common Service Broker** | Receives tenant requests and hands them to a service. Already used by CaaS. |
| **BMaaS service** **[PROPOSED]** | A core service with a controller and an API, like the ACM Service Broker. Validates, selects a host, writes ACM resources, records the instance. |
| **ACM and MCE with Assisted Installer** | The API the service writes. Links each host to its `InfraEnv` ISO. |
| **Landing Zone** | `cloud_infra.yaml`, the metal operator and Ironic, and the HTTP server for ISOs. |
| **BMC (Redfish)** | Out-of-band controller on each server. |
| **Account IAM** | Role definitions and per-instance bindings for tenant users. |

### 3.2 Key Identifiers

> * **`serviceInstanceId`**: generated when a request is accepted. Used for role binding and recorded on the host as a label.
> * **`hostClass`**: the value of the `node-class` label that an `AgentClassification` applies. CaaS host classes select on the same label.
> * **`flowId`**: one identity carried from request to close (BRK-07). It is a label on the `Agent` and the `BareMetalHost`.

### 3.3 Decision Flow

The decisions are asked in this order because BIOS and RAID changes can only be applied before the host is provisioned.

```mermaid
flowchart TD
    A[Request received] --> H[Step 1: select host by class and verify via Redfish]
    H --> Q1{Step 2: BIOS profile requested?}
    Q1 -- No --> Q2
    Q1 -- Yes --> F[GAP: write HostFirmwareSettings from a named profile]
    F --> Q2{Step 3: OS?}
    Q2 -- None --> N[Reserve host; hand over management]
    Q2 -- OS ISO --> I[Bind host to the InfraEnv of the chosen ISO]
    Q2 -- OpenShift node --> O[Keep node-class label; hand to CaaS]
    N --> L[Layers: RAID, network, CPU and GPU settings]
    I --> L
    O --> L
    L --> R[Verify, register instance, start metering]
```

### 3.4 Outcomes and Companion Cases

| Outcome | What the tenant receives | Procedure |
| --- | --- | --- |
| **No OS** | A reserved, BMC-managed machine | [No OS case](bmaas_case_no_os.md) |
| **OS ISO** | A machine booted from the chosen ISO (RHCOS today) | [OS ISO case](bmaas_case_os_iso.md) |
| **OpenShift node** | A node in a tenant cluster | Existing CaaS. See [§6.3](#63-openshift-node-and-pool-sharing-with-caas) |
| **GPU or storage layers** | Applies to any outcome above | [GPU and storage case](bmaas_case_gpu_storage.md) |

### 3.5 Delivery Stages

Each stage is usable on its own and does not assume OpenShift:

| Stage | Scope | Where |
| --- | --- | --- |
| **1. Inventory and OS** | List machines, discover contents, choose an ISO, deploy, give access | This pattern, [OS ISO case](bmaas_case_os_iso.md) |
| **2. Disks and network** | Disk layout, RAID, network, storage-heavy machines | [GPU and storage case](bmaas_case_gpu_storage.md) |
| **3. GPU and tuning** | BIOS profiles and GPU settings | [GPU and storage case](bmaas_case_gpu_storage.md) |
| **4. Cluster node** | Hand machines to CaaS | [§6.3](#63-openshift-node-and-pool-sharing-with-caas) |

### 3.6 Relationship to CaaS

CaaS and BMaaS are **independent services over one shared host pool**. Neither calls the other to run a request. Both find hosts by listing `Agent` objects with the `node-class` label, and a host is allocated to one service at a time ([§6.3](#63-openshift-node-and-pool-sharing-with-caas)). In the Central IT flow, however, **Central IT publishes BMaaS to the tenant first and CaaS second**, and the tenant runs both ([§3.7](#37-order-of-operations-bmaas-before-caas)).

**_Note_**: BMaaS must first be published to the tenant and configured to populate the bare-metal node inventory, making the nodes available for CLaaS to consume.

| Question | Answer |
| --- | --- |
| Can the MSP publish CaaS without BMaaS? | **Technically yes.** CaaS runs today without BMaaS and reads no BMaaS state. The one change BMaaS asks of CaaS is an extra `DoesNotExist` match expression for the exclusion marker ([open item 5](#11-open-items)). It does nothing while no host carries the marker. Without BMaaS, a tenant gets the flat network CaaS has today ([§7.5](#75-tenant-networks)). |
| Can the MSP publish BMaaS without CaaS? | **Yes** for the *No OS* and *OS ISO* outcomes. For the *OpenShift node* outcome, BMaaS hands the host to CaaS ([§6.3](#63-openshift-node-and-pool-sharing-with-caas)). |
| Is BMaaS a prerequisite for CaaS? | **As an ordering step, yes, in the Central IT flow.** Central IT publishes BMaaS to the tenant first, then CaaS. The tenant runs both ([§3.7](#37-order-of-operations-bmaas-before-caas)). **In code, no.** CaaS does not call BMaaS. |
| What do they share? | Host classes (`AgentClassification`), the `Agent` inventory, the Common Service Broker and Account IAM. CaaS also uses the sov-core-networking IPAM service for VIPs. BMaaS would use it for host addresses **[PROPOSED]** ([§7.5](#75-tenant-networks)). |
| What is published separately? | Each service is its own catalog entry. **[ASSUMPTION]** |
| How does the MSP split the pool? | **[PROPOSED]** Publish each host class to CaaS, to BMaaS or to both. For a class published to both, the exclusion marker decides who gets a host first. |

### 3.7 Order of Operations: BMaaS Before CaaS

Central IT **publishes BMaaS to the tenant first, and then CaaS**. The tenant runs and uses both capabilities. BMaaS makes sure the tenant has nodes, addresses and a mapped network. CaaS then builds the cluster on them. The diagram below is the Central IT cluster provisioning flow.

**_Note_**: BMaaS must first be published to the tenant and configured to populate the bare-metal node inventory, making the nodes available for CLaaS to consume.

![Cluster provisioning flow: Central IT, resource availability, network configuration and tenant mapping, then NetBox update](images/cluster-provisioning-flow.png)

The diagram does not name BMaaS. **[ASSUMPTION]** The mapping below is how the lanes divide between the two services.

| Lane in the diagram | Runs in | What happens |
| --- | --- | --- |
| **1. Request and orchestration** | Central IT, SC API | Central IT publishes the service. NetBox holds the inventory and syncs network data. The tenant requests a cluster. |
| **2. Resource availability and procurement** | **BMaaS** | Check that enough nodes and IPs are free. If not, request more from Central IT and check again. This is `PreChecking` and `PreparingPrerequisites` ([§8.1](#81-add)). |
| **3. Network configuration and tenant mapping** | **BMaaS** | Central IT makes the physical and switch-level changes. Each port maps to one tenant. This is `ApplyingNetwork` ([§7.5](#75-tenant-networks)). The Central IT network API is **in progress**. |
| **4. Update and completion** | **CaaS**, then NetBox | CaaS continues the cluster build on the prepared nodes. NetBox is updated with resource, network and tenant mapping. If the NetBox update fails, the Central IT API reverts the changes. |

What this means for the pattern:

* **Hand-off.** BMaaS holds the nodes with the exclusion marker while it prepares them ([§6.3](#63-openshift-node-and-pool-sharing-with-caas)). It then passes them to CaaS as the *OpenShift node* outcome. **[PROPOSED]** This is the reason to keep that outcome ([open item 8](#11-open-items)).
* **The network belongs to the tenant, not to the cluster.** In the diagram one tenant port carries two clusters (Cluster1 and Cluster2). One network per account is the proposal in [§7.5](#75-tenant-networks).
* **NetBox is the source of truth.** The network data BMaaS reads and the mapping it writes go through NetBox and the Central IT API, not through the switch directly. This is part of [open item 9](#11-open-items).
* **What the diagram leaves open.** It does not say who undoes the port mapping if cluster creation fails after the switch change, and it loops on "request more nodes" with no timeout. CaaS today fails terminally with `AgentExhausted`. See [open item 11](#11-open-items).

---

## 4. Step 1 — Select Hardware Using Redfish

Select hardware before writing any provisioning state: **classify** the machines into host classes, **register** them, **verify** one against its class over Redfish, and **select** it.

### 4.1 Define Host Classes

A host class is created by an `AgentClassification` resource in `infraenv`. It runs a gojq query on each agent's inventory and applies the label `agentclassification.agent-install.openshift.io/node-class`.

| Class | CPU | Memory | GPU | Storage | Typical use |
| --- | --- | --- | --- | --- | --- |
| `compute-std` | 2 × 32 cores | 512 GB | None | 2 × 960 GB SSD | General compute |
| `compute-dense` | 2 × 52 cores | 1 TB | None | 4 × 7.68 TB NVMe | Databases |
| `gpu-4x` | 2 × 32 cores | 512 GB | 4 | 2 × 960 GB + 4 × 3.84 TB NVMe | Inference |

The values are examples. Replace them with the real server specifications (see [open question 7](#11-open-items)). Query examples are in [§9.1](#91-agentclassification).

### 4.2 Register Candidate Hosts

CaaS already registers hosts through the Enclave abstraction. There are two routes:

1. **Initial registration.** One entry per machine in `config/cloud_infra.yaml` on the Landing Zone, then the discovery step. Enclave documents this as a **one-time** operation.
2. **Day 2 registration.** Through ACM. The service writes a BMC `Secret`, an `NMStateConfig` and a `BareMetalHost`. **[PROPOSED]**

```yaml
# config/cloud_infra.yaml (excerpt, Enclave field names)
discovery_hosts:
  - name: node04
    macAddress: aa:bb:cc:dd:ee:04
    ipAddress: 10.30.0.14
    redfish: 10.20.0.57              # BMC IP address, not a URL
    rootDisk: /dev/disk/by-path/pci-0000:00:11.4-ata-1.0
    redfishUser: <bmc-user>          # never commit real credentials
    redfishPassword: <bmc-password>   # pragma: whitelist secret
```

```bash
./bootstrap.sh --step discovery          # Sovereign Core
# Enclave equivalent: ansible-playbook playbooks/07-configure-discovery.yaml
oc get bmh -n infraenv
oc get agents -n infraenv --show-labels
```

The machine boots the discovery ISO and appears as an **agent**. Restrict the permissions on `cloud_infra.yaml`, which holds the BMC password in clear text. Only the service identity should read the resulting Kubernetes secrets.

### 4.3 Verify the Host Over Redfish

The Assisted inventory is the cheap first check. Before committing a host to a tenant, the service also runs read-only Redfish calls against the BMC:

| What to verify | Redfish resource | What to check |
| --- | --- | --- |
| Identity | `/redfish/v1/Systems/{id}` | `Manufacturer`, `Model`, `SerialNumber`, `UUID` |
| Power and health | `/redfish/v1/Systems/{id}` | `PowerState`, `Status.Health` = `OK` |
| CPU | `.../Processors` | `Socket`, `TotalCores`, `Model` |
| Memory | `.../Memory` | Capacity, populated DIMMs |
| Storage | `.../Storage` | Controller, drives, RAID capability |
| NICs | `.../EthernetInterfaces` | Ports, speed, MAC |
| Firmware | `/redfish/v1/UpdateService/FirmwareInventory` | BIOS and BMC versions |

```bash
BMC=10.20.0.57
SYS=/redfish/v1/Systems/System.Embedded.1
curl -sk -u "$BMC_USER:$BMC_PASS" "https://$BMC$SYS" \
  | jq '{Manufacturer, Model, SerialNumber, PowerState, Health: .Status.Health}'
```

Run it from a management host, never from a tenant network. Resource names vary by vendor, so test each vendor in the pool and record the paths in the class definition **[VERIFY]**. GPU checks are in the [GPU and storage case](bmaas_case_gpu_storage.md).

### 4.4 Selection Algorithm

Keep the selection deterministic so the same request always gives an explainable result.

CaaS selects in two steps, and BMaaS does the same. `PreChecking` reads and chooses without writing. `PreparingPrerequisites` reserves, all or nothing, and rolls back if any host cannot be taken.

1. List agents (all in one namespace) with the requested `node-class` label that are approved, not bound to a cluster, in state `known-unbound`, not marked `requires-cleanup`, and carry no BMaaS reservation label.
2. Filter by site or jurisdiction when the plan requires it.
3. Run the Redfish verification. Discard failures and set a quarantine label `bmaas.sovereign-core.ibm.com/quarantine`. **[ASSUMPTION]**
4. Prefer the host whose firmware already matches the requested BIOS profile.
5. **Reserve** the host: write the `service-instance-id` and `flow-id` labels on the `Agent` and the `BareMetalHost` in one patch, with `resourceVersion` for optimistic locking.
6. If not enough hosts pass, fail with *insufficient capacity*, the same condition CaaS reports as the terminal reason `AgentExhausted`.

---

## 5. Step 2 — BIOS or No BIOS

"BIOS" means the firmware settings the service controls through Metal3: `HostFirmwareSettings` and the three portable flags in `spec.firmware`.

### 5.1 Decision Matrix

| Option | What the service does | Choose when |
| --- | --- | --- |
| **No BIOS** | Applies nothing. Runs as delivered. | Single-tenant, trusted hardware; speed matters |
| **Portable flags** | Sets `virtualizationEnabled`, `sriovEnabled`, `simultaneousMultithreadingEnabled` | Virtualization or SR-IOV, vendor independence |
| **Named profile** | Writes a versioned vendor profile to `HostFirmwareSettings.spec.settings`, validated by `FirmwareSchema` | GPU, NUMA, power or security tuning; repeatability |
| **Profile and firmware version** | Adds `HostFirmwareComponents.spec.updates` | Validated stacks pinned to a BIOS version |

Use a **named profile** for any GPU or confidential-computing plan, **portable flags** for everything else, and **no BIOS** only for the unmanaged single-tenant case.

### 5.2 How to Reach the Settings

> **[GAP]** ACM and the Enclave abstraction expose **no API for BIOS, firmware versions or RAID**. Choose one route before building. **[PROPOSED]**
>
> | Route | How | Trade-off |
> | --- | --- | --- |
> | **A. Extend the abstraction** | Add the capability to Enclave or ACM and have the service call it | Cleanest layering. Needs a platform change. |
> | **B. Metal3 escape hatch** (recommended for stage 1) | Narrow RBAC for the service on `HostFirmwareSettings` and `HostFirmwareComponents` (write) and `FirmwareSchema` (read), in `infraenv` only | Small, auditable exception to the rule |
> | **C. Direct Redfish** | The service patches the BMC itself | Not recommended. Metal3 and BIOS state can disagree. |
>
> **[VERIFY]** that Metal3 applies these settings in `Preparing` when inspection and automated cleaning are disabled.

### 5.3 Apply a Profile

Apply settings **before** the host is bound to a tenant `InfraEnv`. Once the label is present, ACM sets the image and powers the host on.

```yaml
apiVersion: metal3.io/v1alpha1
kind: HostFirmwareSettings
metadata:
  name: srv-r01-u07
  namespace: infraenv
spec:
  settings:
    # Illustrative names. Read the real ones from status.settings.
    ProcVirtualization: Enabled
    SriovGlobalEnable: Enabled
```

Validate before applying: read `status.schema`, check each name and value against the `FirmwareSchema`, and reject the request if any setting fails. A host changed while `Available` returns to `Preparing` and reboots. GPU-specific settings are in the [GPU and storage case](bmaas_case_gpu_storage.md#5-step-2--apply-a-gpu-bios-profile).

### 5.4 Reset on Removal

BIOS settings persist across tenants. On removal, write the class **baseline profile**, confirm `status.settings` matches, and only then return the host to the pool.

---

## 6. Step 3 — OS or No OS

The OS decision is a choice of **which ISO the metal operator mounts**, or none.

### 6.1 Decision Matrix

| Option | Mechanism | Tenant receives | Procedure |
| --- | --- | --- | --- |
| **A. No OS** | Host is not bound to a tenant `InfraEnv`. Nothing is mounted. | Reserved, BMC-managed machine | [No OS case](bmaas_case_no_os.md) |
| **B. OS ISO** | Host is bound to an `InfraEnv`. ACM supplies the ISO. | Machine booted from the ISO. **Today only RHCOS.** | [OS ISO case](bmaas_case_os_iso.md) |
| **C. OS image on disk** | Metal3 `spec.image` with `format: qcow2` and `userData` **[GAP]** | Machine with an OS on disk | **Future** |
| **D. OpenShift node** | CaaS deploys the cluster | Node in a tenant cluster | [§6.3](#63-openshift-node-and-pool-sharing-with-caas) |
| **E. Externally provisioned** | `spec.externallyProvisioned: true` | Power control only | Adoption of existing machines |

### 6.2 Plans: Combining Steps 2 and 3

| BIOS | OS | Result | Plan name |
| --- | --- | --- | --- |
| No BIOS | No OS | Reserved bare machine, as delivered | `bmaas-raw` |
| Named profile | No OS | Machine tuned for the tenant's own installer | `bmaas-tuned` |
| Named profile | OS ISO | Tuned machine booted from an ISO | `bmaas-os` |
| Named profile with GPU settings | OS ISO | GPU server booted from an ISO | `bmaas-gpu-os` |
| Portable flags | OS ISO | Virtualization host | `bmaas-virt` |
| Named profile | OpenShift node | Worker for a tenant cluster | `bmaas-ocp-node` (via CaaS) |

### 6.3 OpenShift Node and Pool Sharing with CaaS

For an OpenShift node, do not set a BMaaS image. CaaS already installs the cluster. The service only makes sure the host is discovered with the `node-class` label the cluster host class selects on, respects plane enablement and the compact versus worker decision, and waits for agent reclamation before reuse.

A host can be in both the CaaS and BMaaS pools, but it is **allocated to one service at a time** (platform team, 2026-12-09). While allocated to BMaaS it needs an exclusion label so CaaS skips it.

CaaS finds hosts by listing `Agent` objects in all namespaces with the `node-class` label for the requested class. It skips agents that carry the label `clusterrequest.sovereign.cloud.ibm.com/requires-cleanup`, agents that are not approved, agents already bound to a cluster, agents not in state `known-unbound`, and agents reserved by another request. Its reservation is an annotation that **expires after 10 minutes**, so it cannot hold a host for BMaaS.

| Rule | Detail |
| --- | --- |
| Marker | `bmaas.sovereign-core.ibm.com/service-instance-id`, written to the `Agent` and `BareMetalHost` in one patch. It must not expire. **[PROPOSED]** |
| CaaS must honour it | CaaS excludes only `requires-cleanup` and live reservations today. The change is one more `DoesNotExist` match expression next to the existing one in its host selection. **[PROPOSED]** ([open question 5](#11-open-items)) |
| Do not reuse `requires-cleanup` | CaaS removes it after the host is reclaimed. It means "being reclaimed", not "owned by BMaaS". |
| Keep `node-class` | Do not remove it to hide a host. `AgentClassification` re-applies it. |
| Race | Both services use `resourceVersion`. The first patch wins. |

---

## 7. Step 4 — Define the Request, Roles and Wizard

### 7.1 The Request Resource

CaaS owns a `ClusterRequest` in the API group `sovereign.cloud.ibm.com/v1`. It has a status subresource, a short name (`clreq`), a finalizer and one object per instance, named by the instance id and created in the service's own namespace. BMaaS needs an equivalent in the same group. **[PROPOSED]** This is a design proposal, not an existing API.

```yaml
apiVersion: sovereign.cloud.ibm.com/v1alpha1   # group as CaaS; version [PROPOSED]
kind: BareMetalRequest                      # [PROPOSED]
metadata:
  name: <serviceInstanceId>
  namespace: bmaas-service                  # [ASSUMPTION] CaaS uses its own namespace
spec:
  hostClass: gpu-4x
  count: 2
  biosProfile: gpu-inference
  os:
    mode: iso                               # none | iso | openshift-node
    iso: rhcos
  storage:
    raid: boot-mirror
  networkProfile: tenant-a-prod             # picked from provider-published profiles, see 7.5
status:
  phase: PreparingPrerequisites
  conditions: []
```

### 7.2 Parameters

Every value that reaches a BMC, a BIOS setting or an ISO is an **enum** or a provider-published list. Tenants never supply a URL or a raw BIOS setting.

| Parameter | Values | Change |
| --- | --- | --- |
| `hostClass` | Provider-published `node-class` values | Rebuild |
| `count` | 1 to 8 | Rebuild |
| `biosProfile` | `none`, `flags`, `virtualization`, `gpu-inference`, `gpu-training`, `confidential` | Restart |
| `os.mode` | `none`, `iso`, `openshift-node` | Rebuild |
| `os.iso` | `rhcos` (only value today) | Rebuild |
| `storage.raid` | `none`, `boot-mirror`, `data-raid10` | Rebuild |
| `networkProfile` | Provider-published profile names the account is entitled to. Never a CIDR, VLAN or address | Rebuild |
| `bmcAccess` | `service-mediated`, `delegated` | In place |

Cross-field rule: a `gpu*` host class requires a GPU BIOS profile. Reject invalid requests before any host is reserved.

### 7.3 IAM Roles

Tenant access uses Account IAM. The Common Service Broker calls the service with a signed JWT that the service validates, and account roles for the extra endpoints are configured on the service. **[VERIFY]** the role names CaaS declares in Account IAM.

| IAM role | Capabilities |
| --- | --- |
| `BMAAS_ADMIN` | Request and remove instances; change in-place parameters; set BMC access mode |
| `BMAAS_OPERATOR` | Power on, power off, reboot, change boot device, change ISO |
| `BMAAS_VIEWER` | View status, inventory and metering |

Role bindings are created by the tenant owner in the tenant UI. No `iam-proxy` sidecar is needed unless a console ships with the service. In that case use the sidecar decision table in the [Grafana golden pattern](https://github.com/IBM/sovereign-core-catalog/blob/main/docs/golden-pattern/grafana/grafana_case.md).

### 7.4 The Wizard

The experience follows the **cluster service wizard**, not a one-click tile.

**Service provider wizard**

| Step | Content |
| --- | --- |
| **Overview** | Enable BMaaS. Show host classes, free and used machines. |
| **Host setup** | Choose host classes, the OS ISO list and plane enablement per class. |
| **Network profiles** | Define profiles (VLAN or VRF, address pool, gateway, DNS), reserved IP CIDRs, and which accounts may use each profile ([§7.5](#75-tenant-networks)). |
| **Catalog publishing** | Publish the plans a tenant may select. |

**Tenant request**

| Step | Content |
| --- | --- |
| **Hardware** | Host class and count. Shows CPU, memory, GPU and disks. |
| **Operating system** | None, OS ISO or OpenShift node. The ISO list shows only what the provider published. Today: CoreOS. |
| **Disks and network** | RAID choice, **network profile picked from a list**, access. The tenant does not type a CIDR. |
| **Review** | Plan summary and the in-place, restart and rebuild notes. |

### 7.5 Tenant Networks

**Today (CaaS) the flow is flat.** The tenant never supplies a network. For a single-node cluster CaaS takes the machine network from the agent's own interface, or from a platform default when it cannot (`MACHINE_NETWORK_CIDR`). For a multi-node cluster it sets no machine network, and the two VIPs come from the sov-core-networking IPAM service, which is called with the account id, cluster name and subdomain. There is no per-tenant VLAN, VRF or address pool in the request. All tenants land on the same network.

BMaaS cannot copy that. A bare metal host has no overlay, so the tenant network is a real VLAN or VRF on a real switch port, and the service must put each tenant on its own. **[PROPOSED]**

**Who knows what**

| Item | Known by | When |
| --- | --- | --- |
| Network profiles (VLAN or VRF, address pool, gateway, DNS) | MSP | Defined in the provider wizard, **before** BMaaS is published |
| Which accounts may use which profile | MSP | Set when the profile is published to an account |
| Tenant network for one instance | Both | The tenant **picks a published profile**. The service resolves it to the VLAN or VRF, an address and the `NMStateConfig` |
| Host address | The service | Allocated at `ApplyingNetwork`, released on remove |

The MSP therefore knows the tenant network when it publishes BMaaS. The tenant does not supply `machineNetwork`, a CIDR or a VLAN id. A free-typed CIDR would let one tenant ask for another tenant's range or overlap the Reserved IP CIDRs, so the request carries only a profile name.

**A network profile** **[PROPOSED]**

```yaml
# Published by the MSP. Illustrative field names.
name: tenant-a-prod
isolation: vlan              # vlan | vrf
vlanId: 310
addressPool: 10.30.10.0/24   # outside the Reserved IP CIDRs
gateway: 10.30.10.1
dns: [10.30.0.53]
accounts: [<account-id>]     # who may select it
```

**How a request flows**

1. The tenant picks a profile in the wizard. The list shows only profiles the account is entitled to.
2. `PreChecking` rejects an unknown profile, or one the account cannot use, before any host is reserved.
3. `ApplyingNetwork` allocates an address from the profile's pool, writes the `NMStateConfig` (VLAN, address, gateway, DNS) and binds it to the host through the `InfraEnv` label selector.
4. The switch port for the host is placed on the profile's VLAN or VRF. **[GAP]** The service needs a way to do this ([open item 9](#11-open-items)).
5. The BMC network and the provisioning network stay separate from every tenant profile for the whole life of the host.
6. On remove, the address is released, the port returns to the provisioning VLAN, and the `NMStateConfig` is deleted. The orphan check ([§8.3](#83-remove)) includes the address and the port.

**Isolation rules**

* One VLAN or VRF per tenant account, or per instance where the tenant asks for it. **[PROPOSED]**
* Default deny between tenant networks. Traffic leaves only through the gateway the profile names.
* A profile pool never overlaps another profile's pool or the Reserved IP CIDRs. Validate when the MSP saves a profile, and again at request time. CaaS already reports an error when a new cluster range overlaps a deployed one.

**What has to change before this works**

| Change | Owner |
| --- | --- |
| Profiles as a platform object, with per-account entitlement | Platform team, provider wizard |
| Per-tenant address pools and host addresses in sov-core-networking. Today its documented calls allocate VIPs only. **[VERIFY]** | Networking team |
| Switch port and VLAN or VRF programming | Networking team ([open item 9](#11-open-items)) |
| The same profile idea for CaaS, so both services share one network model | CaaS owners |

---

## 8. Step 5 — Lifecycle: Add, Query, Remove

### 8.1 Add

Add is **idempotent by request identity** (BRK-01). The request object is named after the instance id taken from the CRN, so a second provision call for the same id is refused with `409 Conflict` and never reserves a second host. The controller continues from the last completed phase after a restart. CaaS runs 11 phases (`Pending`, `PreChecking`, `PreparingPrerequisites`, `ApplyingACMResources`, `BindingAgent`, `WaitingForRequirements`, `Installing`, `PostInstall`, `Complete`, `Deleting`, `Failed`). `Failed` is terminal: there is no automatic retry. **[PROPOSED]** BMaaS phases, using the same names where they apply:

| Phase | Provision | Verify |
| --- | --- | --- |
| `PreChecking` | Validate the request, choose the hosts without writing anything | Enough free agents |
| `PreparingPrerequisites` | Reserve the chosen host ([§4.4](#44-selection-algorithm)) | Labels present |
| `VerifyingHardware` | Redfish checks | All pass |
| `ApplyingFirmware` | **[GAP]** `HostFirmwareSettings` | `status.settings` match |
| `ApplyingStorage` | **[GAP]** RAID and root device | Volumes visible |
| `ApplyingNetwork` | Allocate a host address from the chosen network profile, write the `NMStateConfig`, place the switch port on the profile's VLAN or VRF **[GAP]** ([§7.5](#75-tenant-networks)) | Link up, address answers, other tenants unreachable |
| `Installing` | Tenant `InfraEnv` and BMH label, or hand to CaaS | `Agent` registered, BMH `Provisioned` |
| `PostInstall` | Role bindings, optional BMC account | Login test |

If a phase fails, the controller rolls back what it created and returns the host to the pool or quarantines it. CaaS reports a failed request with a reason such as `AgentExhausted` (not enough hosts, terminal), `AgentNotFound` (retried every 30 seconds), `OSImagesNotFound` or `RequirementsNotMet`. BMaaS reuses these and adds Redfish, firmware and storage reasons.

When the instance is ready, return access details **by reference to Vault**. CaaS returns the initial administrator password inline in the status response. BMaaS does not repeat that for BMC or machine credentials.

### 8.2 Query

One status surface per instance (BRK-02).

| Field | Source |
| --- | --- |
| Request, parameters | BMaaS service |
| Host name, class | BMH name, `node-class` label |
| Provisioning state | `Agent` conditions and BMH `status.provisioning.state` |
| Power state | `status.poweredOn`, Redfish `PowerState` |
| BIOS drift | `HostFirmwareSettings.status.settings` against the profile |
| Hardware summary | `Agent.status.inventory` |
| Service health | CaaS exposes `sov_caas_service_broker_*` (current, operations in progress, success and failure totals, duration). BMaaS uses `sov_bmaas_service_broker_*` with the same set **[PROPOSED]** names |

**Health gate** for `Ready`: BMH `Provisioned`, `operationalStatus: OK`, Redfish `Status.Health: OK`, and for an OS ISO the host registered as an agent. **[VERIFY]** the `Agent` condition names on the deployed ACM release.

State mapping:

| Metal3 state | Instance state |
| --- | --- |
| `Registering`, `Inspecting`, `Preparing`, `Provisioning` | Provisioning |
| `Provisioned` or `ExternallyProvisioned`, health gate passed | Ready |
| `Provisioned` with `errorType` set | Degraded |
| `Deprovisioning` | Deprovisioning |
| Persistent error | Failed |
| Host back in the pool | Removed |

### 8.3 Remove

Removal is where most leaks happen. Ordered teardown:

1. Retention window and optional backup, if the plan defines one. Local data is lost.
2. Power down, then unbind: relabel the BMH to the base `InfraEnv`, delete the tenant `InfraEnv`. **[VERIFY]** that ACM clears the image.
3. **Clean disks.** Enclave sets `automatedCleaningMode: disabled`, so set `metadata` at minimum **[GAP]**. Metadata mode does not securely erase blocks. Secure erase is an open decision, and the route for cleaning is [open question 3](#11-open-items).
4. Reset firmware to the class baseline ([§5.4](#54-reset-on-removal)).
5. Revoke access: delete delegated BMC accounts, rotate the BMC password, delete `userData` and `networkData` Secrets, remove role bindings.
6. Release the network address, return the switch port to the provisioning VLAN and delete the `NMStateConfig` ([§7.5](#75-tenant-networks)).
7. Orphan check: no Secrets, labels, role bindings or addresses remain.
8. Return the host: rediscover it as an agent with its `node-class` label, then remove the reservation labels. CaaS does this in a fixed order, and BMaaS follows it: mark the agent first, wait until it finishes `reclaiming-rebooting`, then clear the mark. For an OpenShift node wait for agent reclamation first.
9. Close records: stop metering and issue removal evidence. CaaS sends a removal event with every measure set to 0, and BMaaS does the same.

Deleting the request is asynchronous. The API answers `202` with an operation id, answers `404` if the instance is unknown, and the controller does the teardown behind a finalizer.

---

## 9. Final Configuration Reference

Plan-specific manifests are in the variant cases. The objects every plan shares are below. Namespace, label and Secret names are illustrative.

### 9.1 AgentClassification

```yaml
# GPU class: the board VGA device counts as a GPU, so 4 compute GPUs show as 5 entries
apiVersion: agent-install.openshift.io/v1beta1
kind: AgentClassification
metadata:
  name: gpu-4x
  namespace: infraenv
spec:
  labelKey: node-class
  labelValue: gpu-4x
  query: .cpu.count >= 32 and (.gpus | length) >= 5     # [ASSUMPTION] confirm VGA count
---
apiVersion: agent-install.openshift.io/v1beta1
kind: AgentClassification
metadata:
  name: compute-std
  namespace: infraenv
spec:
  labelKey: node-class
  labelValue: compute-std
  query: .cpu.count >= 32 and (.gpus | length) < 2
```

Avoid overlapping queries. Check with `oc get agents -n infraenv --show-labels`.

### 9.2 The Registered Host

Generated by the discovery step. Do not hand-write it:

```yaml
apiVersion: metal3.io/v1alpha1
kind: BareMetalHost
metadata:
  name: node04
  namespace: infraenv
  labels:
    infraenvs.agent-install.openshift.io: infraenv    # links the host to the InfraEnv ISO
  annotations:
    inspect.metal3.io: disabled
spec:
  online: false
  automatedCleaningMode: disabled
  bootMACAddress: "aa:bb:cc:dd:ee:04"
  bmc:
    address: redfish-virtualmedia+https://10.20.0.57/redfish/v1/Systems/1
    credentialsName: node04-bmc-secret
    disableCertificateVerification: true              # Enclave default; set false with a trusted BMC CA
```

### 9.3 Labels Used by the Service

| Label | Purpose | Status |
| --- | --- | --- |
| `infraenvs.agent-install.openshift.io` | Binds a host to an `InfraEnv` | Existing |
| `agentclassification.agent-install.openshift.io/node-class` | Host class | Existing |
| `clusterrequest.sovereign.cloud.ibm.com/requires-cleanup` | Set by CaaS while an agent is reclaimed. Selection skips agents that carry it. BMaaS must also respect it | Existing (CaaS) |
| `bmaas.sovereign-core.ibm.com/service-instance-id` | Durable reservation and CaaS exclusion | **[PROPOSED]** |
| `bmaas.sovereign-core.ibm.com/flow-id` | Flow traceability | **[PROPOSED]** |
| `bmaas.sovereign-core.ibm.com/quarantine` | Host failed verification | **[ASSUMPTION]** |

### 9.4 Where the Code Lives

CaaS ships as one service with a controller and an HTTP API, runs two replicas with leader election, and keeps its resource types, API, controllers, CRDs, deployment manifests and RBAC in separate folders. **[ASSUMPTION]** BMaaS follows the same layout, either as a second controller in the CaaS service or as a separate deployment. **[PROPOSED]** choice:

```
bmaas-service/                # [PROPOSED] repository name to be agreed
├── api/                      # called by the Common Service Broker
├── controller/               # reconciles BareMetalRequest into ACM resources
├── crds/                     # BareMetalRequest [PROPOSED]
├── config/
│   ├── host-classes/         # AgentClassification examples
│   ├── bios-profiles/        # per vendor and model, versioned
│   └── iso-catalog/          # approved ISOs, kept in step with osImages
├── charts/
└── README.md
```

---

## 10. Checklist Summary

Use this checklist when building or onboarding the bare metal service.

### Evaluation Phase

* Inventory the pool: vendor, model, BMC scheme, firmware version, Redfish support.
* Confirm every machine has a Redfish BMC. IPMI-only systems are not supported.
* Define host classes and map each to an `AgentClassification` query.
* Decide which plans are offered (BIOS decision × OS decision).
* Decide how BIOS, RAID and cleaning are reached (route A, B or C).
* Confirm that today's only OS ISO is CoreOS (RHCOS).

### Design Phase

* Write a BIOS profile per vendor and model, and a baseline profile for reset.
* Decide the approved ISO list and keep it in step with `AgentServiceConfig.spec.osImages`.
* Define the network profiles (VLAN or VRF, address pool, gateway, DNS) and which accounts may select each. Keep pools outside the Reserved IP CIDRs and isolate the BMC network ([§7.5](#75-tenant-networks)).
* Decide the data sanitization level on removal.
* Define IAM roles, the wizard and the `BareMetalRequest` resource.

### Implementation Phase

* Register machines and run `./bootstrap.sh --step discovery`. Verify hosts and agents.
* Create the `AgentClassification` resources and verify the labels.
* Implement the Redfish verification and the selection algorithm.
* Implement firmware validation against `FirmwareSchema` for the chosen route.
* Implement the phase order, rollback and idempotent reservation.
* Expose service metrics and add alerts and a runbook in the style of the CaaS alerts runbook.
* Register the service with the Common Service Broker.

### Validation Phase

* Provision each plan end to end on each vendor in the pool.
* Confirm BIOS settings match the profile after provisioning and the baseline after removal.
* Confirm a second request during provisioning does not reserve the same host.
* Provision two instances for two accounts and confirm neither reaches the other's network, and that a profile outside the account's entitlement is rejected before any host is reserved.
* Remove an instance and confirm no accounts, Secrets, labels, addresses or role bindings remain, and that the host is rediscovered.
* Simulate **capacity exhaustion** and a **BMC failure** mid-provision. Confirm a clear failure, rollback and quarantine.

---

## 11. Open Items

These are not answered. They are carried forward as questions, and variant cases refer to them by number.

| # | Question | Owner or next step |
| --- | --- | --- |
| 1 | ~~Compare the BMaaS proposal with the CaaS service.~~ **Answered.** The comparison is folded into [§4.4](#44-selection-algorithm), [§6.3](#63-openshift-node-and-pool-sharing-with-caas), [§7](#7-step-4--define-the-request-roles-and-wizard), [§8](#8-step-5--lifecycle-add-query-remove) and [§9](#9-final-configuration-reference). What remains is **[VERIFY]**: the Account IAM role names CaaS declares. | Platform team |
| 2 | Does Sovereign Core install or extend Enclave, and which release? | Platform team |
| 3 | BIOS, RAID and cleaning: route A, B or C ([§5.2](#52-how-to-reach-the-settings))? | Platform team |
| 4 | Is one `InfraEnv` per tenant supported in `infraenv`, and does ACM re-link a host when its label changes? | Test on the Landing Zone |
| 5 | ~~Which label does CaaS honour as the exclusion marker?~~ **Answered:** none beyond `requires-cleanup` and an unexpired reservation, and neither can hold a host for BMaaS ([§6.3](#63-openshift-node-and-pool-sharing-with-caas)). **Open:** agree the CaaS change that makes host selection skip hosts carrying the BMaaS marker. | CaaS owners |
| 6 | How does an MSP add a non-OpenShift ISO? `osImages` is keyed by OpenShift version. | Platform team |
| 7 | What are the real hardware classes for the table in [§4.1](#41-define-host-classes)? | Hardware inventory |
| 8 | Central IT publishes BMaaS to the tenant first, then CaaS, and the tenant runs both ([§3.7](#37-order-of-operations-bmaas-before-caas)). How does BMaaS hand the prepared nodes to CaaS: does it release the exclusion marker, and does CaaS then select those nodes by `accountId` or by label? | CaaS owners, product owners |
| 9 | Multi-tenant network isolation ([§7.5](#75-tenant-networks)). The Sovereign Core flow is flat today. Who programs the switch port and VLAN or VRF for a host, and can sov-core-networking allocate host addresses per profile, not only VIPs? | Networking team |
| 10 | Is one VLAN or VRF per account enough, or does a tenant need several networks per instance (for example storage and data)? | Product owners |
| 11 | The Central IT flow ([§3.7](#37-order-of-operations-bmaas-before-caas)) has no rollback for the switch change if CaaS fails after it, and the "request more nodes or IPs" loop has no timeout. Who undoes the port mapping, and what is the limit before the request fails with `AgentExhausted`? | Networking team, CaaS owners |

---

## 12. References

* [Red Hat Sovereign Enclave, `stable` branch](https://github.com/rh-ecosystem-edge/enclave/tree/stable)
* [Enclave deployment guide: Discovering new nodes](https://github.com/rh-ecosystem-edge/enclave/blob/stable/docs/DEPLOYMENT_GUIDE.md)
* [Managing bare metal hosts with Red Hat ACM](https://docs.redhat.com/en/documentation/red_hat_advanced_cluster_management_for_kubernetes/2.15/html/clusters/cluster_mce_overview#cim-intro)
* [Metal3 BareMetalHost API](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [Metal3 supported hardware](https://book.metal3.io/bmo/supported_hardware.html)
* [Metal3 provisioning state machine](https://github.com/metal3-io/baremetal-operator/blob/main/docs/BaremetalHost_ProvisioningState.dot)
* [DMTF Redfish specification](https://www.dmtf.org/standards/redfish)
* [Sovereign Core Identity and Access Management](https://www.ibm.com/docs/en/sovereign-core/1.2.0?topic=started-identity-access-management)
* [Sovereign Core: Provisioning clusters (1.1.0)](https://www.ibm.com/docs/en/sovereign-core/1.1.0?topic=service-provisioning-clusters)
* [Sovereign Core: Configuring AgentClassification resources (1.0.0)](https://www.ibm.com/docs/en/sovereign-core/1.0.0?topic=service-configuring-agentclassification-resources)
* [Sovereign Core: Managing bare metal servers as ACM agents, Day 2 (1.2.0)](https://www.ibm.com/docs/en/SSCYBM3_1.2.0/Installation/baremetal-agents-day2.html)
* [IBM/SovereignCore: Cluster as a Service alerts runbook](https://github.com/IBM/SovereignCore/blob/main/runbooks/alerts/cluster-as-a-service-alerts-runbook.md)
* [IAM Integration Golden Pattern: Grafana case study](https://github.com/IBM/sovereign-core-catalog/blob/main/docs/golden-pattern/grafana/grafana_case.md)
