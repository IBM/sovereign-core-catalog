# Bare Metal as a Service Golden Pattern for Sovereign Core

## Case Study: ACM-Driven Bare Metal with Redfish and Selectable BIOS, OS, GPU, CPU and Storage Profiles

> **Audience:** Sovereign Core platform engineers building Bare Metal as a Service (BMaaS) as a **core service**, next to Cluster as a Service (CaaS).  
> **Goal:** Provide a practical, step-by-step guide on how to turn physical servers into a self-service offering. The guide covers selecting hardware through Redfish, deciding whether to manage BIOS and whether to install an OS, and provisioning the compute, accelerator and storage layers through the same stack that Sovereign Core uses for Cluster as a Service: the service calls the **ACM APIs**, ACM and the Enclave tooling drive **Metal3 and Ironic**, and Ironic talks Redfish to the BMC.

---

> **Status: DRAFT for review.** BMaaS is a **core Sovereign Core service**. It is modelled on CaaS. The layering (service, then ACM APIs, then the ACM and Enclave abstraction, then Metal3 and Ironic, then Redfish) is confirmed from the Red Hat Sovereign Enclave source (`rh-ecosystem-edge/enclave`, `stable` branch), IBM documentation and the public `IBM/SovereignCore` runbooks. **Cluster as a Service does not call the Metal3 API. It calls the ACM API.** Statements about how a BMaaS service component would be built that still need confirmation are marked **[PROPOSED]**, **[ASSUMPTION]** or **[VERIFY]**. Four open questions were answered by the platform team on 2026-12-09 and are recorded in [§13](#13-source-basis-and-open-questions). See §13 before publishing.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Platform Capabilities](#2-platform-capabilities)
3. [What We Are Building](#3-what-we-are-building)
4. [Architecture and System Interactions](#4-architecture-and-system-interactions)
5. [Step 1 — Select Hardware Using Redfish](#5-step-1--select-hardware-using-redfish)
6. [Step 2 — BIOS or No BIOS](#6-step-2--bios-or-no-bios)
7. [Step 3 — OS or No OS](#7-step-3--os-or-no-os)
8. [Step 4 — Define the CPU, GPU, Storage and Network Layers](#8-step-4--define-the-cpu-gpu-storage-and-network-layers)
9. [Step 5 — Define the Service: Host Classes, Request, Roles and Wizard](#9-step-5--define-the-service-host-classes-request-roles-and-wizard)
10. [Step 6 — Lifecycle: Add, Query, Remove](#10-step-6--lifecycle-add-query-remove)
11. [Final Configuration Reference](#11-final-configuration-reference)
12. [Checklist Summary](#12-checklist-summary)
13. [Source Basis and Open Questions](#13-source-basis-and-open-questions)
14. [References](#14-references)

---

## 1. Overview

Sovereign Core already turns bare metal into something a tenant can consume. **Cluster as a Service (CaaS)** takes registered bare metal machines, asks ACM to boot them from an OpenShift ISO, and builds a tenant OpenShift cluster. ACM uses the metal operator underneath. CaaS is a core service, and so is BMaaS.

BMaaS starts with the **same first two steps as CaaS**:

1. **Connect to the hardware.** The machine is registered in the ACM host inventory: a Redfish BMC secret, a `BareMetalHost`, an `NMStateConfig` and an `InfraEnv` in the `infraenv` namespace.
2. **Drop in an ISO.** ACM binds the machine to an `InfraEnv`, and the metal operator boots it remotely from that ISO over Redfish virtual media.

CaaS stops at an OpenShift installation ISO. BMaaS makes the choice explicit and gives the tenant more control. Every physical decision becomes a reviewable step:

1. **Which machine?** Select hardware by host class, and verify it by querying its Baseboard Management Controller (BMC) over **Redfish**.
2. **BIOS or no BIOS?** Decide whether the service owns firmware settings (virtualization, SR-IOV, boot mode and so on) or leaves the machine as delivered.
3. **OS or no OS?** Decide whether the tenant receives a bare machine, a machine booted from an **OS ISO**, or an OpenShift node. **Today the only OS ISO is CoreOS (RHCOS).** Other choices, such as RHEL, are part of the design but are future work.
4. **Which layers?** Depending on answers 2 and 3, provision CPU, GPU, storage and network settings.

The service is built in layers, and **BMaaS calls the same layer CaaS calls: the ACM APIs.** ACM, together with the Enclave tooling on the Landing Zone, turns those requests into Metal3 `BareMetalHost` objects. The metal operator and Ironic then drive the BMC over Redfish. The service does not need to know that Metal3 exists, except for the few settings that ACM does not expose (BIOS, RAID and disk cleaning). This pattern marks those **[GAP]** (see [§2.0](#20-the-layers-who-calls-what) and [§2.7](#27-capability-summary)).

Unlike the Grafana IAM pattern, there is no web application to integrate with OIDC and no catalog package to import. The service is built **into the platform** with the same shape as CaaS: a service broker that owns a request resource, a wizard for the service provider, and tenant access controlled through IAM (see [§9.4](#94-iam-roles)).

---

## 2. Platform Capabilities

Before designing a plan, it helps to understand the building blocks. They come from three places: the ACM layer that CaaS calls, the upstream Metal3 project underneath it, and the capabilities Sovereign Core already exposes around bare metal.

For more information see:

* [Red Hat Sovereign Enclave (`stable` branch)](https://github.com/rh-ecosystem-edge/enclave/tree/stable)
* [Managing bare metal hosts with Red Hat ACM (central infrastructure management)](https://docs.redhat.com/en/documentation/red_hat_advanced_cluster_management_for_kubernetes/2.15/html/clusters/cluster_mce_overview#cim-intro)
* [Metal3 user guide: BareMetalHost API](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [Metal3 supported hardware](https://book.metal3.io/bmo/supported_hardware.html)
* [Sovereign Core documentation](https://www.ibm.com/docs/en/sovereign-core/1.2.0)

### 2.0 The Layers: Who Calls What

Cluster as a Service does **not** use the Metal3 API. It uses the **ACM API**. ACM in turn relies on an abstraction (the Assisted Installer integration in ACM and MCE, plus the Enclave tooling that sets it up on the Landing Zone), and only that abstraction calls the metal operator and Ironic. BMaaS follows the same path.

| Layer | Component | Objects | Written by |
| --- | --- | --- | --- |
| 1. Service | Common Service Broker and the service broker (CaaS today, BMaaS **[PROPOSED]**) | Service request (`ClusterRequest` for CaaS) | Tenant, through the broker |
| 2. ACM API | ACM and MCE central infrastructure management, with Assisted Installer | `InfraEnv`, `Agent`, `AgentClassification`, `NMStateConfig`, `AgentServiceConfig`, `ClusterImageSet`, `ClusterDeployment` | The service and the provider |
| 3. ACM and Enclave abstraction | The host registration and ISO binding between ACM and the metal operator, set up by the Enclave discovery playbook and `cloud_infra.yaml` | BMC `Secret`, `BareMetalHost` with the label `infraenvs.agent-install.openshift.io` | Enclave and ACM, not the service |
| 4. Metal operator | `baremetal-operator` and Ironic, run on the Landing Zone with podman | `BareMetalHost`, `HostFirmwareSettings`, `FirmwareSchema`, `HostFirmwareComponents` | The layer above. The service only for **[GAP]** items |
| 5. Hardware | Redfish BMC on each server | Systems, Chassis, UpdateService | Ironic. The service for read-only verification |

The rule of this pattern: **the BMaaS service writes ACM objects.** It touches Metal3 objects only where ACM has no equivalent, and each such place is marked **[GAP]**.

What the Enclave abstraction sets on every host, taken from the Enclave source:

* The `BareMetalHost` is created in the `infraenv` namespace with the label `infraenvs.agent-install.openshift.io: infraenv`. That label is what links the host to the ISO that the `InfraEnv` generates.
* The Assisted Installer **BMH controller** (the Baremetal Agent Controller, in `assisted-service`) does the binding. It finds the `InfraEnv` named in the BMH label, waits until the `InfraEnv` has an ISO download URL, and then sets `spec.image.url` to that URL, `spec.image.format` to `live-iso` and `spec.online` to `true`. This is how every discovery ISO is booted today, so **`live-iso` is already in use on the Landing Zone**. See [§7.3](#73-option-b-os-iso) for what `live-iso` means.
* `inspect.metal3.io: disabled`. Metal3 inspection is **off**. Hardware inventory comes from the Assisted agent, not from Metal3.
* `automatedCleaningMode: disabled`. Metal3 disk cleaning is **off**.
* The BMC address is `redfish-virtualmedia+https://<bmc>/redfish/v1/Systems/<id>`, with `disableCertificateVerification: true` (a default that a sovereign site should change).
* The metal operator and Ironic do not run in the cluster. They run as podman containers on the Landing Zone, with a kubeconfig that points at the management cluster, and the Ironic API listens on port 6385.

### 2.1 The `BareMetalHost` Resource (Lowest Layer)

This section and §2.2 to §2.5 describe the **lowest layer**. The service does not write these objects, except for the items marked **[GAP]** in [§2.7](#27-capability-summary). They are described here because ACM and Enclave create them, and because the gaps depend on them.

A `BareMetalHost` (BMH) represents one physical server. The `spec` is what you want. The `status` is what Metal3 observed. Provisioning starts only when all of the following are true:

* `spec.image.url` points to a valid image visible from the cluster and from the host, **or** `spec.customDeploy` is set.
* `spec.online` is `true`.
* All BMC details are present.

To deprovision, clear the image URL and `customDeploy`.

| Field | Purpose | Used in this pattern for |
| --- | --- | --- |
| `spec.bmc.address` | BMC endpoint. The URL scheme selects the driver. | Step 1 (Redfish selection) |
| `spec.bmc.credentialsName` | Secret holding BMC `username` and `password`. | Step 1; handled by the service only |
| `spec.bmc.disableCertificateVerification` | Skip BMC TLS verification. | Dev clusters only |
| `spec.bootMACAddress` | Provisioning NIC. | Step 4 (network) |
| `spec.bootMode` | `UEFI`, `UEFISecureBoot` or `legacy`. | Step 2 (BIOS) |
| `spec.architecture` | CPU architecture, for example `x86_64`. | Step 1 (selection) |
| `spec.firmware` | Three vendor-neutral flags: `simultaneousMultithreadingEnabled`, `sriovEnabled`, `virtualizationEnabled`. | Step 2 (BIOS) |
| `spec.raid` | Hardware or software RAID volumes. | Step 4 (storage) |
| `spec.rootDeviceHints` | Which disk receives the OS. | Step 4 (storage) |
| `spec.image` | OS image `url`, `checksum`, `checksumType`, `format`. | Step 3 (OS) |
| `spec.customDeploy` | Alternative deploy method instead of an image. | Step 3 (OS) |
| `spec.userData`, `networkData`, `metaData` | Secret references for first-boot configuration. | Step 3, Step 4 |
| `spec.preprovisioningNetworkDataName` | Network configuration for the inspection and provisioning ramdisk. | Step 4 (network) |
| `spec.automatedCleaningMode` | `metadata` or `disabled`. | Step 6 (remove) |
| `spec.externallyProvisioned` | Metal3 manages power only. Something else installed the OS. | Step 3 (OS) |
| `spec.online` | Desired power state. | All steps |
| `status.provisioning.state` | Current lifecycle state. | Query |
| `status.hardware` | Inspection results (see [§2.4](#24-hardware-inspection-data)). | Step 1 |
| `status.operationalStatus`, `errorType`, `errorMessage` | Health and error detail. | Query |

### 2.2 BMC Addressing and Redfish Variants

The `bmc.address` URL scheme selects both the protocol and the boot method. This choice is the first hardware decision in the pattern.

| Hardware | Boot method | `bmc.address` format | Notes |
| --- | --- | --- | --- |
| Generic Redfish | iPXE | `redfish://<host>/redfish/v1/Systems/<id>` | Needs a provisioning network the host can reach. |
| Generic Redfish | Virtual media | `redfish-virtualmedia://<host>/redfish/v1/Systems/<id>` | **Must not** be used for Dell machines. |
| Dell iDRAC 8+ | iPXE | `idrac-redfish://<host>/redfish/v1/Systems/System.Embedded.1` | |
| Dell iDRAC 8+ | Virtual media | `idrac-virtualmedia://<host>/redfish/v1/Systems/System.Embedded.1` | Needs iDRAC 9 firmware v6.10.30.00+ or iDRAC 8 firmware v2.75.75.75+. |
| HPE iLO 5 and 6 | iPXE or virtual media | `redfish://` or `redfish-virtualmedia://` (or `ilo5-*` aliases) | RAID management is available on iLO 6 only. |

Virtual media works with no provisioning network, which suits sovereign and air-gapped sites. iPXE needs DHCP, TFTP and HTTP reachability from the host. Legacy vendor protocols (`ilo4://`, `ilo5://`, `irmc://`) have been removed from current releases.

Append `+https` (or `+http`) to the scheme to force the BMC transport, for example `redfish-virtualmedia+https://`. Sovereign Core examples use `redfish-virtualmedia+https://`, and the pattern uses the `+https` form throughout.

### 2.3 Provisioning State Machine

Metal3 moves each host through a fixed set of states. The pattern maps these states to the Sovereign Core instance states in [§4.5](#45-state-mapping).

```
None ──► Unmanaged            (no BMC details)
None ──► Registering          (BMC details set)
Registering ──► Inspecting    (not externallyProvisioned, inspection enabled)
Registering ──► Preparing     (inspection disabled)
Registering ──► ExternallyProvisioned
Inspecting ──► Preparing
Preparing ──► Available       (RAID and firmware settings applied)
Available ──► Provisioning    (image or customDeploy set, online = true)
Available ──► Preparing       (RAID or firmware settings changed)
Available ──► Inspecting      (inspect annotation)
Provisioning ──► Provisioned
Provisioned ──► Deprovisioning
Deprovisioning ──► Available  (cleaning done)
any ──► PoweringOffBeforeDelete ──► Deleting
```

BIOS and RAID changes are applied in `Preparing`, before the host is `Available`. This is why the BIOS decision (Step 2) must be made **before** the OS decision (Step 3) for a new host.

In the Enclave flow the host is created with inspection and automated cleaning disabled. The ACM and Enclave abstraction then sets the image and powers the host on once the `InfraEnv` label is present. **[VERIFY]** whether `Preparing` still applies `HostFirmwareSettings` and `spec.raid` under these settings. The answer decides which route §6 can use.

### 2.4 Hardware Inspection Data

During `Inspecting`, Metal3 boots an agent ramdisk and records what it finds in `status.hardware` (also exposed as a `HardwareData` resource): CPU model, count and clock, RAM, NICs with MAC and speed, storage devices with size, type, WWN and serial number, system vendor and BIOS version.

> **Note:** In the Enclave flow Metal3 inspection is **disabled** (`inspect.metal3.io: disabled`), so `status.hardware` is not the source of hardware data. The inventory comes from the **Assisted agent** running in the discovery ISO and is read from `Agent.status.inventory` (CPU, memory, interfaces, disks and `gpus`). Neither Metal3 inspection nor the BMC can be relied on for accelerators. The Sovereign Core platform team confirmed that GPUs are discovered from a running OS ([§5.6](#56-discover-devices-from-a-deployed-os)). The discovery ISO is such an OS.

### 2.5 Firmware Resources

| Resource | Purpose |
| --- | --- |
| `HostFirmwareSettings` | One per host. `status.settings` holds the full vendor BIOS settings (often 100 to 200 values). `spec.settings` holds the desired changes. Changes are applied in `Preparing`. |
| `FirmwareSchema` | Read-only. Defines allowed values for each setting, taken from the BMC. Use it to reject invalid values before they reach the host. One schema can serve many hosts. |
| `HostFirmwareComponents` | Tracks BIOS and BMC firmware versions. `spec.updates` lists component and image URL pairs. |

The three flags in `BareMetalHost.spec.firmware` are portable across vendors. Everything else is vendor-specific and goes through `HostFirmwareSettings`.

### 2.6 Sovereign Core Bare Metal Capabilities

Sovereign Core uses Metal3 only at the bottom of its stack ([§2.0](#20-the-layers-who-calls-what)). The platform installs on bare metal through the Metal3 baremetal-operator and Ironic, mounts the RHCOS ISO over **Redfish virtual media**, and requires a Redfish-compatible BMC (IPMI-only systems are not supported). The Cluster service (CaaS) **does not call Metal3**. It calls the **ACM APIs** and consumes bare metal as Assisted Installer **agents** in Red Hat ACM. Hosts are `BareMetalHost` objects in the `infraenv` namespace with BMC addresses of the form `redfish-virtualmedia+https://…`.

CaaS is the reference for this pattern. It runs as the **ACM Service Broker** in the `acm-service-broker` namespace, as one service with a controller and an HTTP API (two replicas, leader election), and receives provisioning requests from the Common Service Broker. A tenant request becomes a `ClusterRequest` resource in the group `sovereign.cloud.ibm.com/v1`, named by the instance id, with a status subresource and a finalizer. It moves through 11 phases: `Pending`, `PreChecking`, `PreparingPrerequisites`, `ApplyingACMResources`, `BindingAgent`, `WaitingForRequirements`, `Installing`, `PostInstall`, `Complete`, `Deleting` and `Failed`. `Failed` is terminal, with no automatic retry. The service provider configures it through a wizard (Overview, Host setup, Network settings, Catalog publishing). BMaaS should reuse these concepts instead of introducing new ones. §13 compares the proposal with the service.

**_Note_**: BMaaS must first be published to the tenant and configured to populate the bare-metal node inventory, making the nodes available for CLaaS to consume.

| Capability | How it appears in Sovereign Core | Reused in this pattern |
| --- | --- | --- |
| **Landing Zone** | A RHEL bare metal machine that holds `cloud_infra.yaml`, the metal operator (`baremetal-operator` and `ironic`, run with podman and quadlet; Ironic API on port 6385), Quay and an HTTP server for ISOs. It deploys the management cluster. | Where Metal3 runs, outside the cluster, with a kubeconfig for the management cluster |
| **`cloud_infra.yaml`** | Lists the machines outside the control plane under `discovery_hosts`: `name`, `macAddress`, `ipAddress`, `redfish` (BMC IP), `rootDisk`, `redfishUser`, `redfishPassword` and an optional `bmcSystemId`. | Pool inventory (Step 1) |
| **Discovery step** | `./bootstrap.sh --step discovery` (the Enclave playbook `07-configure-discovery.yaml`) creates or updates the BMC `Secret`, `BareMetalHost`, `NMStateConfig` and `InfraEnv` resources. It is idempotent, but Enclave documents it as a **one-time** convenience. Later changes go through ACM. | Registering hosts |
| **Agent** | A registered bare metal machine that booted the discovery ISO and is known to ACM. | The unit of inventory |
| **Agent classification** | An `AgentClassification` resource that labels agents from hardware-inventory queries. Host classes in the cluster service select on that label. | Host class selection (Step 1) |
| **OS images** | `AgentServiceConfig.spec.osImages`, matched by `ClusterImageSet` entries. A missing image causes `ClusterDeploymentOSImagesNotFound`. | OS ISO catalog (Step 3) |
| **Plane enablement** | Toggles that allow a host class for control plane nodes, worker nodes, or both. Both off hides the class from tenants. | Class visibility |
| **Virtual IP subnet and reserved IP CIDRs** | The VIP subnet must be a subset of the Machine Network and cannot be changed after creation. Reserved CIDRs are excluded from automatic allocation. | Network layer (Step 4) |
| **Compact cluster** | Control plane and worker on the same nodes. | OpenShift node option |
| **Agent reclamation** | After deletion, agents enter a reclaim process and cannot be reused until it finishes. | Remove flow (Step 6) |
| **Agent exhaustion** | Reason `AgentExhausted`: too few free agents of the class. Terminal. (The public runbook calls this `ClusterDeploymentAgentExhausted`.) | Capacity check |
| **Service metrics** | `sov_caas_service_broker_*` counters, gauges and duration histograms, labelled by `operation` (`deploy` or `undeploy`) and `failure_reason`. | Service metrics (Step 6) |
| **`HardwareProfile` catalog entry** | Catalog schema describing vendor, CPU, memory, storage, confidential computing and a Kubernetes device plugin. Example: the Deutsche Telekom `otc-bms-gpu4` profile. | Host class metadata |
| **Account IAM** | Product-level role definitions and per-instance bindings. | Tenant roles (§9.4) |

### 2.7 Capability Summary

"ACM API" is what the service writes. "Underneath" is what ACM and Enclave drive. **[GAP]** means that ACM exposes no equivalent, so the pattern must either reach through to Metal3 or extend the abstraction ([§6](#6-step-2--bios-or-no-bios)).

| Capability | ACM-layer API (service writes) | Underneath (Metal3, Ironic, BMC) | Gap |
| --- | --- | --- | --- |
| Register a physical host | BMC `Secret`, `NMStateConfig` and `BareMetalHost` in `infraenv`, created by the Enclave discovery step or by ACM host inventory | The metal operator registers the BMC with Ironic | No |
| Boot from an ISO | `InfraEnv` (ISO type, SSH key, ignition override, kernel arguments). The label `infraenvs.agent-install.openshift.io` on the BMH selects the `InfraEnv` | The Assisted BMH controller sets `spec.image` with `format: live-iso`. The metal operator mounts the ISO over Redfish virtual media | No |
| Hardware inventory | `Agent.status.inventory` (CPU, memory, interfaces, disks, `gpus`) | None. Inspection is disabled | No |
| Host classification | `AgentClassification` | None | No |
| OS ISO catalog | `AgentServiceConfig.spec.osImages`, `ClusterImageSet` | None | No |
| Host network configuration | `NMStateConfig` | None | No |
| OpenShift node deployment | `ClusterDeployment` and `AgentClusterInstall`, created for a `ClusterRequest` | None | No |
| Power control | Edit of the BMH `spec.online` in ACM host inventory. No separate ACM power API **[VERIFY]** | Ironic through Redfish | Partial |
| Installation disk | `cloud_infra.yaml` `rootDisk` and the agent installation disk **[VERIFY]** | `spec.rootDeviceHints` | Partial |
| BIOS read and write | None | `HostFirmwareSettings`, `FirmwareSchema` | **[GAP]** |
| Firmware version management | None | `HostFirmwareComponents` | **[GAP]** |
| RAID configuration | None | `spec.raid` | **[GAP]** |
| Disk cleaning and secure erase | None. Enclave sets `automatedCleaningMode: disabled` | `spec.automatedCleaningMode` | **[GAP]** |
| Out-of-band hardware verification | Not an ACM function | Redfish read-only calls to the BMC | Direct |
| Hardware class catalog metadata | Sovereign Core catalog `HardwareProfile` | None | No |
| Tenant roles | Account IAM role definitions and bindings | None | No |
| Lifecycle orchestration | Service broker: Add, Query, Remove | None | No |

---

## 3. What We Are Building

The goal is a core service where a tenant requests bare metal and the platform provisions it to a **plan**. A plan is a named, supported combination of answers to the three decisions, offered as a preset in the wizard:

* **Hardware** is chosen by host class (CPU, memory, GPU, storage, network), validated through Redfish, and reserved for the tenant.
* **BIOS** is either left as delivered or set from a named, validated profile.
* **OS** is none, an **OS ISO** (today only CoreOS), or an OpenShift node.

Every combination is expressed as ACM desired state (and, for the **[GAP]** items in [§2.7](#27-capability-summary), Metal3 desired state) that the BMaaS service applies, observes and records.

As with CaaS, there are two audiences. The **service provider** (the MSP or system owner) enables the service and defines host classes, the OS ISO list and the network ranges. The **tenant** requests machines from what the provider published.

### Components involved

| Component | Role |
| --- | --- |
| **Common Service Broker** | The entry point that receives tenant requests and hands them to a service broker. Already used by CaaS. |
| **BMaaS service** **[PROPOSED]** | A core service broker with a controller and an API, like the ACM Service Broker. Validates the request, selects a host, writes ACM resources (and Metal3 resources only for the gaps), observes status and records the instance. |
| **ACM and MCE with Assisted Installer** | The API the service writes: `InfraEnv`, `Agent`, `NMStateConfig`, `AgentClassification`, `AgentServiceConfig`. Links each `BareMetalHost` to the ISO of its `InfraEnv`. |
| **Landing Zone** | Holds `cloud_infra.yaml`, the metal operator and Ironic (podman containers), and the HTTP server that serves ISOs. |
| **Metal3 Baremetal Operator** (`baremetal-operator`) | Underneath ACM. Reconciles `BareMetalHost` resources. Talks to Ironic. |
| **Ironic** | Drives the BMC through Redfish. Performs inspection, cleaning, BIOS and RAID changes, and ISO or image deployment. |
| **BMC (Redfish)** | Out-of-band management controller on each server. Source of truth for hardware identity, power and PCIe inventory. |
| **Host pool** | The `BareMetalHost` objects and ACM agents that are free, grouped by `AgentClassification` label. |
| **Account IAM** | Role definitions and per-instance role bindings for tenant users. |

### Key identifiers

> * **`serviceInstanceId`**: the runtime identifier generated when a tenant request is accepted. Used for role binding, and recorded on the `BareMetalHost` as a label so a host can always be traced back to its tenant instance.
> * **`hostClass`**: the hardware class (for example `gpu-4x`). It is the value of the `node-class` label that an `AgentClassification` resource applies to ACM agents. The same label is what CaaS host classes select on, so BMaaS and CaaS share one classification model.
> * **`flowId`**: one identity carried from request to close (see [§4.4](#44-flow-traceability)).

### Delivery scope

Build the service in stages. Each stage is usable on its own and does not assume OpenShift:

| Stage | Scope | Sections |
| --- | --- | --- |
| **1. Inventory and OS** | List the available machines, discover what they contain, choose an OS ISO, deploy it, and give the tenant access. | §5, §7 |
| **2. Disks and network** | Define the disk layout, RAID and the network for the machines, including which machine is used mainly for storage. | §8.3, §8.4 |
| **3. GPU and tuning** | Apply BIOS profiles and GPU configuration. | §6, §8.2 |
| **4. Cluster node** | Hand machines to CaaS as OpenShift nodes. | §7.4 |

---

## 4. Architecture and System Interactions

### 4.1 Architecture Diagram

Sovereign Core separates a **Landing Zone** from the cluster it deploys. The same pieces that stand up the control plane are reused to provision other bare metal:

![Landing Zone, control plane and bare metal pool](images/bmaas-landing-zone-architecture.png)

Enclave draws the same split. The Landing Zone (RHEL and Quay) deploys the management cluster (ACM, Quay and AAP), and the management cluster manages the compute fleet:

![Enclave architecture map: Landing Zone, management cluster and compute fleet](images/enclave-archmap.png)

*Source: Red Hat Sovereign Enclave, `docs/ArchMap.png` (MIT licence).*

* The **Landing Zone** holds `cloud_infra.yaml`, the **metal operator** with Ironic, and an **HTTP server** that serves ISOs.
* To build the control plane, the OpenShift installer produces the ISO, it is placed on the HTTP server, and the metal operator boots three free bare metal machines remotely from it.
* `cloud_infra.yaml` points at **all the other bare metal machines**, not the control plane hosts. Enclave documents this file as a **one-time** way to register hosts. After that, ACM manages them. This is the **pool inventory** for BMaaS.
* When ACM receives a cluster request, it works through its own APIs and the abstraction beneath them. The metal operator boots the chosen machines from the ISO of the matching `InfraEnv`. BMaaS uses the same mechanism and lets the tenant choose the ISO.

```mermaid
flowchart LR
    T[Tenant] -->|BMaaS request| CSB[Common Service Broker]
    CSB --> S[BMaaS service]
    S -->|1. validate request| S
    S -->|2. select host by node-class| P[(Agents classified by AgentClassification)]
    S -->|3. write ACM resources| ACM[ACM and MCE: InfraEnv, Agent, NMStateConfig]
    ACM --> ABS[ACM and Enclave abstraction: BareMetalHost linked to InfraEnv ISO]
    ABS --> BMO[Metal operator and Ironic on Landing Zone]
    BMO -->|Redfish virtual media| BMC[Server BMC]
    ISO[HTTP server: OS ISOs] -.->|ISO| BMC
    BMC --- H[Physical server: CPU / GPU / disks / NICs]
    S -->|read-only Redfish checks| BMC
    S -.->|GAP: BIOS, RAID, cleaning| BMO
    BMO -->|status| ABS
    ABS -->|Agent and BMH status| S
    S -->|roles| IAM[Account IAM]
```

### 4.2 Decision Flow

The three questions determine which ACM resources the service writes, and which Metal3 resources it writes for the gaps. The decisions are asked in this order because BIOS and RAID changes can only be applied before provisioning.

```mermaid
flowchart TD
    A[Request received] --> H[Step 1: select host by class via Redfish]
    H --> Q1{Step 2: BIOS profile requested?}
    Q1 -- No --> Q2
    Q1 -- Yes --> F[GAP: write HostFirmwareSettings from named profile; validate with FirmwareSchema; host passes through Preparing]
    F --> Q2{Step 3: OS?}
    Q2 -- None --> N[Reserve host; power per plan; hand over management]
    Q2 -- OS ISO --> I[Bind host to the InfraEnv for the chosen ISO; metal operator boots it over Redfish virtual media]
    Q2 -- OpenShift node --> O[Keep node-class label; hand to CaaS; compact or worker]
    N --> L[Step 4: layers still apply: RAID, network, CPU/GPU BIOS flags]
    I --> L
    O --> L
    L --> R[Verify, register instance, start metering]
```

### 4.3 Add Flow

```
Tenant    BMaaS service         ACM / Enclave          Metal3 / Ironic        BMC (Redfish)
  │ request      │                    │                       │                     │
  │─────────────►│                    │                       │                     │
  │              │ validate request   │                       │                     │
  │              │ select free Agent  │                       │                     │
  │              │   by node-class    │                       │                     │
  │              │────────── GET /Systems (read only) ────────┼────────────────────►│
  │              │◄───────── CPU, memory, GPU ────────────────┼─────────────────────│
  │              │ label Agent with   │                       │                     │
  │              │   serviceInstanceId│                       │                     │
  │              │ [if BIOS: GAP]     │                       │                     │
  │              │ write HostFirmwareSettings ───────────────►│ Preparing           │
  │              │                    │                       │──── set BIOS ──────►│
  │              │                    │                       │──── reboot ────────►│
  │              │ [if OS ISO]        │                       │                     │
  │              │ create InfraEnv,   │                       │                     │
  │              │ NMStateConfig;     │                       │                     │
  │              │ relabel BMH        │                       │                     │
  │              │───────────────────►│ ISO URL set on BMH    │                     │
  │              │                    │──────────────────────►│ Provisioning        │
  │              │                    │                       │─ virtual media: ISO ►│
  │              │                    │ Agent registers       │                     │
  │              │ observe Agent, BMH │◄──────────────────────│                     │
  │              │◄───────────────────│ Provisioned, Known    │                     │
  │              │ record instance + IAM                      │                     │
  │◄─ endpoints ─│                    │                       │                     │
```

### 4.4 Flow Traceability

Each flow carries one **flow identity** from request to close, following the L0 brokered lifecycle patterns (BRK-07). For BMaaS this means the same identity appears on:

* the BMaaS request record,
* a label on the `Agent` and the `BareMetalHost` (`sovereign-core.ibm.com/flow-id`), **[ASSUMPTION]** label name to be agreed. `InfraEnv.spec.agentLabels` can put it on every agent that boots a given ISO,
* each Redfish action performed by Ironic (visible in BMC logs by timestamp and host),
* the metering record, and
* the removal evidence (cleaning result and BMC power-off).

### 4.5 State Mapping

| Metal3 `provisioning.state` (BMH) | Sovereign Core instance state | Notes |
| --- | --- | --- |
| `Registering`, `Inspecting`, `Preparing` | Provisioning | Includes BIOS and RAID application |
| `Available` (not claimed) | n/a (pool) | Not a tenant instance |
| `Available` (claimed, waiting) | Provisioning | Host reserved, image not yet set |
| `Provisioning` | Provisioning | |
| `Provisioned` or `ExternallyProvisioned` | Ready | Requires health gate (§10.2) |
| `Provisioned` with `errorType` set | Degraded | For example power or BMC fault |
| `Deprovisioning` | Deprovisioning | Cleaning in progress |
| Any state with a persistent error | Failed | Retry or clean up, never silent |
| Host returns to the pool | Removed | Records closed, billing stopped |

For an OS ISO, the BMH state alone is not enough. The `Agent` conditions (for example `Connected` and `Validated`) show whether the booted ISO has reached ACM. Include them in the health gate of §10.2. **[VERIFY]** the condition names on the deployed ACM release.

---

## 5. Step 1 — Select Hardware Using Redfish

Select hardware before writing any provisioning state. The selection has three parts: **register** the machines so ACM and the metal operator can reach them, **classify** them into host classes, and **verify** a specific machine against its class using Redfish.

### 5.1 Define Host Classes

A host class is a named, comparable bundle of capabilities. It is the unit a plan references. In Sovereign Core it is the value of the `node-class` label that an `AgentClassification` resource puts on an ACM agent (see [§9.1](#91-host-classes)), and it can be described in the catalog as a `HardwareProfile`.

| Class | CPU | Memory | GPU | Storage | Network | Typical use |
| --- | --- | --- | --- | --- | --- | --- |
| `compute-std` | 2 sockets, 32 cores each | 512 GB | None | 2 × 960 GB SSD (boot) | 2 × 25 GbE | General compute, OpenShift worker |
| `compute-dense` | 2 sockets, 52 cores each | 1 TB | None | 4 × 7.68 TB NVMe | 2 × 100 GbE | Databases, analytics |
| `gpu-4x` | 2 sockets, 32 cores each | 512 GB | 4 accelerators | 2 × 960 GB (boot) + 4 × 3.84 TB NVMe | 2 × 100 GbE | Inference |
| `gpu-8x` | 2 sockets, 48 cores each | 2 TB | 8 accelerators | 2 × 960 GB (boot) + 8 × 3.84 TB NVMe | 4 × 200 GbE | Training, large model serving |

The numbers are examples. Replace them with the specification of the real servers ([§13](#13-source-basis-and-open-questions), question 16).

Record each class in the catalog with the same fields as the existing `HardwareProfile` schema (`cpuSpec`, `memory`, `storageSpec`, `confidentialComputing`, `k8sIntegration`) so sovereignty attributes (jurisdiction, supply chain attestation) travel with the class.

### 5.2 Register Candidate Hosts

Registering a host is what CaaS already does, and it goes through the Enclave abstraction. There are two routes:

1. **Initial registration.** Add one entry per machine to `config/cloud_infra.yaml` on the Landing Zone and run the discovery step. Enclave documents this as a **one-time** operation.
2. **Day 2 registration.** Add, remove or change hosts through ACM. Enclave states that any later operation must go through ACM, not through `cloud_infra.yaml`. The BMaaS service uses this route and writes the same three objects as the discovery step: a BMC `Secret`, an `NMStateConfig` and a `BareMetalHost`. **[PROPOSED]**

Each `discovery_hosts` entry carries the machine name, MAC address, IP address, its **Redfish BMC address** and its root disk. Keep the machine out of the control plane list. The field names below are the ones documented in the Enclave deployment guide:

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
    # bmcSystemId: "1"               # optional, default "1". Dell iDRAC uses System.Embedded.1
```

Then run the discovery step on the Landing Zone:

```bash
./bootstrap.sh --step discovery          # Sovereign Core
# Enclave equivalent: ansible-playbook playbooks/07-configure-discovery.yaml
```

The step is idempotent. It creates the `infraenv` namespace and pull secret, an `InfraEnv` named `infraenv` (x86_64, `minimal-iso`, with an SSH key and NTP sources), and then, for each entry, an `NMStateConfig`, a BMC secret named `<name>-bmc-secret` and a `BareMetalHost`. The metal operator mounts the discovery ISO over Redfish virtual media. The machine boots, reports its hardware and appears as an **agent**. The step waits until an agent exists for every MAC address in the list. It skips hosts that are already discovered, based on the BMC address. The resulting `BareMetalHost` looks like this (generated, do not hand-write it):

```yaml
apiVersion: metal3.io/v1alpha1
kind: BareMetalHost
metadata:
  name: node04
  namespace: infraenv
  labels:
    infraenvs.agent-install.openshift.io: infraenv    # links the host to the InfraEnv ISO
  annotations:
    inspect.metal3.io: disabled                       # hardware comes from the Assisted agent
spec:
  online: false                                       # the Assisted BMH controller sets true, and sets spec.image (format live-iso), once the InfraEnv has an ISO
  automatedCleaningMode: disabled
  bootMACAddress: "aa:bb:cc:dd:ee:04"
  bmc:
    address: redfish-virtualmedia+https://10.20.0.57/redfish/v1/Systems/1
    credentialsName: node04-bmc-secret
    disableCertificateVerification: true              # Enclave default; set false where the BMC has a trusted CA
```

Check the result:

```bash
oc get bmh -n infraenv
oc get agents -n infraenv --show-labels
```

The prerequisite is that the `baremetal-operator` and `ironic` containers are running on the Landing Zone. Enclave runs them with podman, and the metal operator as a persistent quadlet unit. If discovery stalls, the recovery procedure in the Sovereign Core troubleshooting guide (stop and remove the `metal3-ironic` pod and `baremetal-operator`, delete the agents, power the hosts on and re-run discovery) applies to BMaaS machines too.

Store BMC credentials in the platform secret store, not in Git. `cloud_infra.yaml` holds the BMC user and password in clear text, so restrict the file permissions on the Landing Zone. Only the BMaaS service identity should be able to read the resulting Kubernetes secrets.

### 5.3 Verify the Host Over Redfish

The Assisted agent inventory gives CPU, memory, NICs, disks and GPU entries, but the BMC and Metal3 cannot be relied on for a complete accelerator picture (see [§2.4](#24-hardware-inspection-data)). The service therefore performs a **Redfish verification** before it commits a host to a tenant. These are standard Redfish resources:

| What to verify | Redfish resource | What to check |
| --- | --- | --- |
| Identity | `/redfish/v1/Systems/{id}` | `Manufacturer`, `Model`, `SerialNumber`, `UUID` match the registered host |
| Power and health | `/redfish/v1/Systems/{id}` | `PowerState`, `Status.Health` = `OK` |
| CPU | `/redfish/v1/Systems/{id}/Processors` | `Socket`, `TotalCores`, `TotalThreads`, `Model` |
| GPU | `/redfish/v1/Systems/{id}/Processors` and `/redfish/v1/Chassis/{id}/PCIeDevices` | Entries with `ProcessorType` of `GPU` or accelerator PCIe devices; count and model |
| Memory | `/redfish/v1/Systems/{id}/Memory` | Total capacity, populated DIMMs, `Status.Health` |
| Storage | `/redfish/v1/Systems/{id}/Storage` | Controller, drives, capacity, media type, RAID capability |
| NICs | `/redfish/v1/Systems/{id}/EthernetInterfaces` | Port count, speed, MAC |
| Firmware | `/redfish/v1/UpdateService/FirmwareInventory` | BIOS and BMC versions against the plan's allowed range |
| Secure Boot | `/redfish/v1/Systems/{id}/SecureBoot` | `SecureBootEnable` state, when the plan requires it |

> **[VERIFY]** Resource availability and naming vary by vendor and firmware, and no single protocol works across all BMCs and BIOSes. Treat Redfish as the **first check**, and the OS discovery report of [§5.6](#56-discover-devices-from-a-deployed-os) as the authoritative source for GPUs. Test each hardware vendor in the pool and record the exact paths in the class definition.

Example check using `curl` against a BMC (run from a management host, never from a tenant network):

```bash
BMC=10.20.0.57
SYS=/redfish/v1/Systems/System.Embedded.1

# Health and identity
curl -sk -u "$BMC_USER:$BMC_PASS" "https://$BMC$SYS" \
  | jq '{Manufacturer, Model, SerialNumber, PowerState, Health: .Status.Health}'

# Count GPUs among processors
curl -sk -u "$BMC_USER:$BMC_PASS" "https://$BMC$SYS/Processors?\$expand=*(\$levels=1)" \
  | jq '[.Members[] | select(.ProcessorType == "GPU")] | length'
```

### 5.4 Selection Algorithm

The service selects a host with this logic. Keep it deterministic so the same request always yields an explainable result.

CaaS selects in two steps and BMaaS does the same. `PreChecking` is read-only and records the chosen hosts on the request. `PreparingPrerequisites` reserves them, all or nothing, with optimistic locking, and rolls back if any host cannot be taken.

1. List the agents (all in one namespace) that carry the requested `node-class` label, are approved, not bound to a cluster, in state `known-unbound`, not marked `requires-cleanup`, and have no `flow-id` label. Match each to its `BareMetalHost` by name.
2. Filter by site or jurisdiction when the plan requires it.
3. Run the Redfish verification of §5.3. Discard any host that fails, and set a `bmaas.sovereign-core.ibm.com/quarantine` label so it is not selected again until reviewed. **[ASSUMPTION]** label name.
4. Prefer the host whose firmware already matches the requested BIOS profile, to avoid an extra reboot cycle.
5. **Reserve** the host by writing `serviceInstanceId` and `flow-id` labels on the `Agent` (and the matching `BareMetalHost`) in a single patch. Use `resourceVersion` for optimistic locking so two requests cannot reserve the same host.
6. If not enough hosts pass, fail the request with an *insufficient capacity* error. This is the CaaS reason `AgentExhausted` (the public runbook calls it `ClusterDeploymentAgentExhausted`).

### 5.5 Questions to Ask for Your Service

* Which host classes does the service offer, and are they homogeneous (same vendor and firmware)?
* Which BMC schemes are in the pool (§2.2)? A pool with mixed vendors needs a Redfish check per vendor.
* Does the site require iPXE (provisioning network) or virtual media (no provisioning network)?
* Is there a jurisdiction or supply chain attestation requirement on the hardware?
* Is the vendor specification sheet for the server model available? Use it as the baseline to compare against what discovery reports.

### 5.6 Discover Devices from a Deployed OS

There is no single out-of-band protocol that reports every device on every server. Redfish coverage of GPUs and PCIe devices varies by vendor and firmware, and Metal3 inspection (disabled in Enclave) does not list accelerators. The reliable method is to deploy a minimal OS and ask the hardware from the inside, using standard Linux tools.

Run discovery as a short first pass, before the host is offered to tenants:

1. **Use the discovery OS that is already running.** The Assisted discovery ISO is a live RHCOS system, and its agent already reports `.gpus` to ACM. Enclave sets `sshAuthorizedKey` on the `InfraEnv`, so an MSP public key is injected and `ssh core@host` works. **[VERIFY]** this on the deployed release. If a fuller inventory than the agent gives is needed, no extra image is required. A general-purpose **MSP-owned discovery image** (Option C in §7.1, future) is the fallback.
2. **Connect** from the BMaaS service or a management host over SSH. Use SSH for each server in the pool, one at a time or in parallel, because the GPUs may be on only some of the servers.
3. **Prepare the tools.** RHCOS has no package manager for ad hoc installs. Presence and model of a GPU can be read **without any driver or extra tool** from sysfs (see [§5.7](#57-gpu-discovery-without-a-driver-the-node-feature-discovery-approach)). Use the tools that ship with RHCOS for the rest (**[VERIFY]** for `lspci`, `lsblk`, `ip` and `dmidecode`), and run anything that needs a driver (`nvidia-smi`) from a container image pulled from the **MSP-owned Quay**, once a driver exists. Do not pull from the public internet.
4. **Run the standard tools** and collect the output as one JSON report per host:

   | Device | Tool |
   | --- | --- |
   | CPU, NUMA | `lscpu`, `numactl --hardware` |
   | GPU (presence, model) | PCI sysfs read (§5.7), or `lspci -nn` |
   | GPU (health, memory, partitions) | `nvidia-smi -L` or the vendor equivalent. **Needs the vendor driver.** |
   | Disks | `lsblk -J`, `nvme list` |
   | NICs | `ip -j link`, `ethtool` |
   | System, DIMMs | `dmidecode` |

5. **Store the report** with the host record and compare it to the hardware class (§5.1) and to the Redfish data (§5.3). Quarantine hosts that disagree.
6. **Clean and release.** Remove the discovery OS with cleaning enabled, remove the SSH key, then return the host to the pool. Discovered values feed the `AgentClassification` queries of §9.1.

Use existing tools. The service only has to make sure the tool is present and is run, and that the result is collected. The agent inventory in ACM (`.cpu.count`, `.memory.physicalBytes`, `.gpus`) is the cheap first check. The OS report is the authoritative one. For OS = D (OpenShift), GPU discovery after the node joins uses Node Feature Discovery and the GPU operator instead.

**Platform team answer (2026-12-09).** The platform does not discover GPUs from an OS today. The expectation is that it works as it would on any other Linux system: a GPU driver has to be installed first, and then a CLI is run to discover the GPUs. The team pointed to the internal logic of the Node Feature Discovery (NFD) project as the reference. The next section summarises that logic, which shows that detecting that a GPU **exists** does not need a driver at all.


### 5.7 GPU Discovery Without a Driver (the Node Feature Discovery Approach)

NFD is the Kubernetes SIG project that the GPU Operator and the OpenShift NFD Operator rely on to find GPUs on a node. Its PCI source (`source/pci/utils.go`) has no dependency on a GPU driver. It reads the **PCI sysfs tree** that the Linux kernel exposes for every PCIe device:

| NFD behaviour | Detail |
| --- | --- |
| Where it reads | `/sys/bus/pci/devices/<address>/` |
| Mandatory attributes | `class`, `vendor`, `device`, `subsystem_vendor`, `subsystem_device` |
| Optional attributes | `sriov_totalvfs`, `iommu_group/type`, `iommu/intel-iommu/version` |
| Normalisation | The leading `0x` is removed, and the class is cut to four hex digits so the programming interface byte is dropped. For example `0x030200` becomes `0302`. |
| Which classes it publishes | A whitelist. The default is `03` (display controllers), `0b40` (co-processors) and `12` (processing accelerators). The NVIDIA GPU Operator narrows it to `0300` (VGA) and `0302` (3D controller). |
| Label | By default `feature.node.kubernetes.io/pci-<class>_<vendor>.present=true`. With the label fields set to `vendor` only, the form the NVIDIA documentation shows is `pci-10de.present=true`, where `10de` is the NVIDIA vendor ID. |

The same read can be done on a live RHCOS system with nothing installed. This sketch lists display controllers, 3D controllers and accelerators with their vendor and device IDs:

```bash
# Run on the discovery OS. No driver, no package manager, no extra tools.
for d in /sys/bus/pci/devices/*; do
  c=$(cat "$d/class")
  case "$c" in
    0x03*|0x0b40*|0x12*)
      echo "$(basename "$d") class=${c:0:6} vendor=$(cat "$d/vendor") device=$(cat "$d/device")"
      ;;
  esac
done
# vendor 0x10de = NVIDIA, 0x1002 = AMD, 0x8086 = Intel
# class 0x0300 = VGA (board display device), 0x0302 = 3D controller (compute GPU)
```

What this means for the service:

| Question | Needs a driver? | Method |
| --- | --- | --- |
| Is a GPU present, how many, which vendor and model? | **No** | PCI sysfs read (above), or the Assisted agent `.gpus` |
| Is the GPU healthy, how much memory, are partitions (MIG) active? | **Yes** | `nvidia-smi` or the vendor tool, after the driver is installed |
| Is the GPU usable by workloads? | **Yes** | GPU Operator and device plugin (OS = D), or a driver in the OS image (OS = C, future) |

This is consistent with the platform team's answer, with one refinement. A driver is needed to get **health, memory and partitioning**, but not to get **presence and model**. For the first stage, count and identify GPUs from sysfs, and treat driver-level checks as part of the later GPU stage (§3, stage 3). **[VERIFY]** that the RHCOS live system exposes the full PCI tree and that the Assisted agent `.gpus` list matches it, on the target hardware. The VGA entry counts as a GPU in the agent list, which matches the class `0300` row above.

---

## 6. Step 2 — BIOS or No BIOS

"BIOS" here means **firmware settings** the service controls through Metal3 (`HostFirmwareSettings` and the `spec.firmware` flags). The decision is whether the service **owns** those settings.

> **[GAP]** ACM and the Enclave abstraction expose **no API for firmware settings, firmware versions or RAID**, and Enclave creates hosts with inspection and automated cleaning disabled. There are three routes. **[PROPOSED]** Choose one before building:
>
> | Route | How | Trade-off |
> | --- | --- | --- |
> | **A. Extend the abstraction** | Add the capability to Enclave or ACM (for example an Enclave plugin or a task that writes `HostFirmwareSettings`) and have the service call that. | Cleanest layering. Needs a change in the platform. |
> | **B. Metal3 escape hatch** (recommended for the first stage) | Give the service identity RBAC to create and patch `HostFirmwareSettings` and `HostFirmwareComponents`, and to read `FirmwareSchema`, in the `infraenv` namespace only. | Breaks the "service writes only ACM objects" rule in a small, auditable way. |
> | **C. Direct Redfish** | The service patches the BMC BIOS settings itself. | Not recommended. Bypasses Ironic, so Metal3 state and BIOS state can disagree. |
>
> **[VERIFY]** that Metal3 applies these settings in `Preparing` when inspection and automated cleaning are disabled.

### 6.1 Decision Matrix

| Option | What the service does | Choose when | Trade-off |
| --- | --- | --- | --- |
| **No BIOS** (as delivered) | Applies nothing. Host runs with whatever the factory or last owner left. | The tenant owns firmware; hardware is single-tenant and trusted; speed matters. | Settings may drift or leak from the previous tenant. Not repeatable. |
| **Portable flags only** | Sets `spec.firmware` (`virtualizationEnabled`, `sriovEnabled`, `simultaneousMultithreadingEnabled`). | You need virtualization or SR-IOV and want vendor independence. | Limited to three settings. |
| **Named BIOS profile** | Writes a vendor-specific profile to `HostFirmwareSettings.spec.settings`, validated by `FirmwareSchema`. | GPU, NUMA, power or security tuning is required; repeatability and audit are required. | Profiles are per vendor and model; needs maintenance. |
| **Profile plus firmware version** | Adds `HostFirmwareComponents.spec.updates` to pin BIOS and BMC versions. | Validated stacks (GPU driver or OpenShift release tested against a BIOS version). | Longest provision time; firmware images must be mirrored locally. |

**Recommendation:** use a **named BIOS profile** for any plan that includes a GPU or confidential computing, and **portable flags** for everything else. Use **no BIOS** only for the unmanaged, single-tenant case. In every case, a *reset to baseline* on removal prevents settings carrying over between tenants.

### 6.2 What a BIOS Profile Contains

A profile is a versioned list of setting names and values, keyed by vendor and model family. The setting names below are illustrative. Always read the real names from the host's `HostFirmwareSettings.status.settings`.

| Intent | Typical setting category | Why |
| --- | --- | --- |
| Virtualization | CPU virtualization, IOMMU | Required for KVM, OpenShift Virtualization and GPU passthrough |
| SR-IOV | SR-IOV global enable | Network and GPU partitioning |
| GPU support | Memory-mapped I/O above 4 GB, PCIe ATS, above-4G decoding | Large-BAR GPUs fail to initialize without them |
| Performance | Power profile (performance), C-states, NUMA / sub-NUMA clustering | Consistent latency and throughput |
| Hyperthreading | Logical processor | Capacity versus isolation trade-off |
| Boot | UEFI, Secure Boot (`bootMode: UEFISecureBoot`) | Measured and verified boot |
| Confidential computing | TDX or SEV-SNP enablement | Matches a `HardwareProfile` that declares `confidentialComputing` |

### 6.3 Applying a Profile

Metal3 applies firmware settings while the host is in `Preparing`. A reboot is part of that. This is route B of §6. Apply them **before** the host is bound to a tenant `InfraEnv`, because once the label is present ACM sets the image and powers the host on.

```yaml
apiVersion: metal3.io/v1alpha1
kind: HostFirmwareSettings
metadata:
  name: srv-r01-u07
  namespace: infraenv
spec:
  settings:
    # Illustrative names. Replace with the names reported by your vendor.
    ProcVirtualization: Enabled
    SriovGlobalEnable: Enabled
    MmioAbove4Gb: Enabled
    SysProfile: PerfOptimized
```

Validate before applying:

1. Read `status.schema` to find the `FirmwareSchema` for the host.
2. For each setting, check that the name exists and the value is within the schema's `allowable_values`, `lower_bound`, `upper_bound` or `max_length`.
3. Reject the request at validation time if any setting fails. Do not let the host be rebooted into an invalid configuration.

If the host is already `Available` and you change settings, it returns to `Preparing`. Plan for the extra reboot time.

### 6.4 Firmware Versions

When a plan pins firmware, use `HostFirmwareComponents`:

```yaml
apiVersion: metal3.io/v1alpha1
kind: HostFirmwareComponents
metadata:
  name: srv-r01-u07
  namespace: infraenv
spec:
  updates:
    - component: bios
      url: https://artifacts.mgmt.example/firmware/r760-bios-2.3.5.bin
    - component: bmc
      url: https://artifacts.mgmt.example/firmware/idrac9-7.10.50.bin
```

Host firmware images from a **local, signed mirror**. In a sovereign deployment the BMC must never fetch from the internet.

### 6.5 Reset on Removal

BIOS settings persist across tenants. The Remove flow (§10.3) must:

1. Write the **baseline profile** for the class to `HostFirmwareSettings`.
2. Confirm `status.settings` matches the baseline.
3. Only then return the host to the pool.

---

## 7. Step 3 — OS or No OS

BMaaS starts the way CaaS does: connect to the hardware, then drop in an ISO. The OS decision is therefore a choice of **which ISO the metal operator mounts**, or none.

### 7.1 Decision Matrix

| Option | Mechanism | Tenant receives | Choose when |
| --- | --- | --- | --- |
| **A. No OS (hardware only)** | The `BareMetalHost` is not labelled for an `InfraEnv`, so nothing is mounted. Host stays registered and reserved. | A reserved, BMC-managed machine. | The tenant installs its own OS through its own tooling. |
| **B. OS ISO** | The host is bound to an `InfraEnv` through the BMH label `infraenvs.agent-install.openshift.io`. ACM supplies the ISO, and the metal operator mounts it over Redfish virtual media. | A machine booted from the chosen ISO. **Today only CoreOS (RHCOS).** | The tenant wants a machine with an OS. This is the default BMaaS path and the same first step as CaaS. |
| **C. OS image written to disk** | Metal3 layer **[GAP]**: `spec.image` with `url`, `checksum`, `checksumType`, `format` (for example `qcow2`), plus `userData` and `networkData` | A machine with the OS installed on its disk. | **Future.** Needed for general-purpose Linux with first-boot configuration. |
| **D. OpenShift node** | Host classified as an agent. Sovereign Core CaaS deploys the cluster. | A node in a tenant OpenShift cluster, as control plane, worker or compact node. | The tenant wants a Kubernetes cluster, not a server. This is the existing CaaS service. |
| **E. Externally provisioned** | `spec.externallyProvisioned: true` | Power control only, for a host whose OS was installed by something else. | Adopting an existing machine. |

### 7.2 Option A: No OS

"No OS" is not "no service". The service still reserves the machine, applies the BIOS decision, configures RAID and network, and manages power. It must also decide **who holds BMC access**.

| Model | Tenant access | Risk |
| --- | --- | --- |
| **Service-mediated** (recommended) | Tenant uses service actions: power, boot device, change ISO. The platform keeps the BMC credentials. | Smaller feature set; strongest sovereignty. |
| **Delegated BMC account** | The service creates a scoped Redfish account for the tenant for the instance lifetime. | Tenant can change firmware and BMC settings unless the role is restricted. Must be removed on teardown. |
| **Out-of-band network exposure** | Tenant reaches the BMC network directly. | Not recommended. Breaks isolation. |

Whichever model is used, the Remove flow must **delete any delegated account and rotate the BMC password**.

> **Note:** Metal3 treats a host without an image as `Available`. A reserved, no-OS host is therefore held by **labels and `consumerRef`**, not by Metal3 state. The service must enforce that nothing else, including CaaS, selects it.

### 7.3 Option B: OS ISO

This is the same mechanism CaaS uses for the OpenShift ISO, and it goes through ACM. The service creates an `InfraEnv`, which makes ACM generate an ISO. The service then labels the `BareMetalHost` with the name of that `InfraEnv`. ACM and the metal operator mount the ISO over Redfish virtual media and boot the machine from it.

```yaml
apiVersion: agent-install.openshift.io/v1beta1
kind: InfraEnv
metadata:
  name: bmaas-<serviceInstanceId>         # [PROPOSED] one InfraEnv per tenant instance
  namespace: infraenv
spec:
  cpuArchitecture: x86_64
  imageType: minimal-iso                  # as Enclave uses for discovery
  sshAuthorizedKey: "<public key>"        # injected into the live OS
  agentLabels:
    sovereign-core.ibm.com/flow-id: "<flowId>"      # [ASSUMPTION] label name
  pullSecretRef:
    name: pullsecret
  nmStateConfigLabelSelector:
    matchLabels:
      infraenvs.agent-install.openshift.io: bmaas-<serviceInstanceId>
```

```bash
# Bind the host to the tenant InfraEnv. ACM sets the ISO and powers the host on.
oc label bmh node04 -n infraenv \
  infraenvs.agent-install.openshift.io=bmaas-<serviceInstanceId> --overwrite
```

**[VERIFY]** that the `BareMetalHost`, `NMStateConfig` and `InfraEnv` must share a namespace, that more than one `InfraEnv` may exist in `infraenv`, and that ACM re-links a host when its label changes.

#### What `live-iso` is

`live-iso` is a value of `BareMetalHost.spec.image.format`, next to `raw`, `qcow2`, `vdi` and `vmdk`. It tells Metal3 and Ironic **not to write an image to disk**. Instead the ISO that `spec.image.url` points to is attached to the machine as virtual media, and the machine boots straight from it. Taken from the Metal3 user guide and the Assisted Installer source:

| Property | What it means for BMaaS |
| --- | --- |
| **Boot, not deploy** | No deploy ramdisk (IPA) is used and nothing is written to disk. The machine runs the ISO from memory. Reboot the machine and the state is gone. |
| **Virtual media only** | The feature is designed for Redfish virtual media. Over iPXE the booted OS cannot read anything from the ISO except its own kernel and initramfs. This is another reason the platform uses `redfish-virtualmedia+https://`. |
| **No checksum** | `checksum` is required for every other format and is **ignored** for `live-iso`. Metal3 does not verify the ISO. |
| **No `rootDeviceHints`, no `userData`** | Because nothing is written to disk, root device hints are not used. Ironic cannot pass `userData` together with the ISO. First-boot configuration has to be **inside the ISO**, which is what the `InfraEnv` does with the SSH key and ignition override. |
| **Two uses** | Run an ephemeral load, or hand the machine to a third-party installer that ships as an ISO. Assisted Installer is the second case: the discovery ISO is an RHCOS live system with an agent, and the agent later runs the real install. |
| **Who sets it** | The Assisted BMH controller. It copies the `InfraEnv` ISO download URL into `spec.image.url`, sets `format: live-iso` and `online: true`, and clears the image again if the host is not in `Ready` or `Available`. Enclave does not set it directly. |

**Platform team answer (2026-12-09).** *Can a plain RHCOS live ISO be mounted for a tenant?* **In theory, yes.** This is exactly how tenant OpenShift clusters on bare metal are provisioned today: RHCOS is booted on the bare metal machine first, and the install continues from there. Two points keep this from being a simple "mount any ISO":

* The ISO that ACM serves for an `InfraEnv` is not a bare RHCOS image. It is RHCOS **plus the Assisted agent ignition**. A tenant machine booted from it registers with ACM as an agent. That is what the pattern in this section uses.
* A truly plain RHCOS ISO, without the agent, would have to be mounted through the Metal3 layer with `format: live-iso` and a URL on the Landing Zone web server. That is a **[GAP]** item: ACM would not manage that host.


**The ISO list is an MSP-controlled catalog.** The tenant selects from a short list and never supplies a URL.

| ISO | Status | Notes |
| --- | --- | --- |
| **CoreOS (RHCOS)** | **Available today** | The ISO that Sovereign Core already uses for installation and agent discovery. |
| RHEL | Future | Needs an installable image and first-boot configuration. **[VERIFY]** |
| Other Linux | Future | Same requirements as RHEL. |
| Windows | Out of scope for now | Needs an image that can take first-boot configuration. **[VERIFY]** the supported tooling before offering it. |

In CaaS the list is `AgentServiceConfig.spec.osImages`, which must agree with the `ClusterImageSet` entries. In Enclave each `osImages` entry has `cpuArchitecture`, `openshiftVersion`, `url` and `version`, and points at an RHCOS live ISO on the Landing Zone web server. The list is therefore keyed by **OpenShift version**, and a non-OpenShift ISO such as RHEL has no obvious place in it. A BMaaS ISO catalog should still follow the same rule so that one source of truth drives both services. How an MSP adds a non-OpenShift ISO is an open question (§13, question 6).

Rules for sovereign deployments:

* Host ISOs on the **Landing Zone HTTP server**, reachable from the BMC through its virtual media client and from the provisioning network.
* **Do not rely on a checksum field.** Metal3 ignores `checksum` for `live-iso`. Protect the ISO another way: serve it from the Landing Zone over HTTPS, keep the source ISOs in `AgentServiceConfig.spec.osImages` signed and verified by the MSP when they are downloaded, and restrict write access to the web server directory.
* The **MSP owns** the ISOs, the package repositories and the licences. A Red Hat image needs a valid subscription held by the MSP. Tenants never receive or supply a key.
* Mirror everything locally. A machine must never fetch packages from the public internet.

**What the tenant can do with RHCOS.** RHCOS is an image-based OS that is configured at first boot with Ignition. It is built to be an OpenShift node rather than a general-purpose server, and it has no package manager for ad hoc installs. State this plainly in the service description. A tenant that needs a general-purpose Linux server needs Option C when it becomes available. Note also that the ISO is a **live system** (see "What `live-iso` is"). It runs from memory and does not install RHCOS to disk, so tenant state does not survive a reboot. RHCOS is written to disk only by the Assisted installer as part of building a cluster. Until Option C exists, "OS ISO" therefore means a **live RHCOS machine** that the tenant can reach by SSH or console, with the limits stated above. **[VERIFY]** that ACM offers no way to install RHCOS to disk without a cluster.

### 7.4 Option D: OpenShift Node

For an OpenShift node, do not set a BMaaS image. Sovereign Core CaaS already handles installation. The BMaaS service only needs to:

1. Make sure the host is registered in `infraenv` and discovered as an agent that carries the label the cluster service host class selects on. The label must match **exactly**, per the CaaS runbook. It is applied by an `AgentClassification` resource.
2. Respect plane enablement: whether the class may be a control plane node, a worker node, or both.
3. Respect the compact versus separate worker decision.
4. Wait for **agent reclamation** to finish before the host is eligible again.

This is the one case where BMaaS is a **thin wrapper** over an existing service.

#### Can a host be in both the CaaS and BMaaS pools?

**Platform team answer (2026-12-09): in theory, yes.** A host is discovered once and is a candidate for both services. It is **allocated to one service at a time**. Once a host is allocated to BMaaS, it needs a **label** so that CaaS leaves it out of the OpenShift provisioning pool. The rules that follow from this:

1. **BMaaS marks an allocated host.** The `bmaas.sovereign-core.ibm.com/service-instance-id` label ([§5.4](#54-selection-algorithm), [§11](#11-final-configuration-reference)) is the exclusion marker. It is written to the `Agent` and the `BareMetalHost` in one patch with optimistic locking.
2. **CaaS must honour the marker.** The ACM Service Broker lists agents in all namespaces by the `node-class` label and skips those that carry `clusterrequest.sovereign.cloud.ibm.com/requires-cleanup`, are not approved, are bound to a cluster, are not in state `known-unbound`, or are reserved by another request (annotations `reserved-by`, `reserved-namespace` and `reserved-at`). Those are the only exclusions. The reservation **expires after 10 minutes**, so it cannot hold a host for BMaaS, and `requires-cleanup` is removed by the controller once the agent is reclaimed, so it cannot either. **[PROPOSED]** The change to CaaS is one more `DoesNotExist` match expression for the BMaaS label, next to the `requires-cleanup` one in the CaaS host selection. It must be agreed with the CaaS owners ([§13](#13-source-basis-and-open-questions), question 9).
3. **Do not remove the `node-class` label to hide a host.** The `AgentClassification` controller applies that label again from the inventory query, so the two would fight.
4. **The check is symmetrical.** BMaaS already skips agents that are bound to a cluster (§5.4, step 1). When a host leaves BMaaS, remove the marker only after the Remove flow of [§10.3](#103-remove) has finished, and after agent reclamation if the host came from CaaS.
5. **Race.** If both services try to take the same host at the same moment, the one that patches first wins. Both must use `resourceVersion` on the `Agent`, otherwise the rule in item 1 is not enough.

### 7.5 Combining Steps 2 and 3

| BIOS decision | OS decision | Result | Typical plan |
| --- | --- | --- | --- |
| No BIOS | No OS | Reserved bare machine, as delivered | `bmaas-raw` |
| Named profile | No OS | Reserved machine tuned for the tenant's own installer | `bmaas-tuned` |
| Named profile | OS ISO | Tuned machine booted from an ISO | `bmaas-os` |
| Named profile with GPU settings | OS ISO | GPU server booted from an ISO | `bmaas-gpu-os` |
| Named profile | OpenShift node | Worker for a tenant cluster | `bmaas-ocp-node` (via CaaS) |
| Portable flags | OS ISO | Virtualization host | `bmaas-virt` |

---

## 8. Step 4 — Define the CPU, GPU, Storage and Network Layers

The answers to Steps 2 and 3 determine which of these layers the service configures and which the tenant owns. Every layer follows the same rule: **declare it in the request, apply it through ACM where ACM exposes it, otherwise through Metal3 (the [GAP] items of §2.7), and verify it from the host or the BMC**. In the tables below, `BMH` and `HostFirmwareSettings` entries are Metal3-layer objects, so they are gap items unless the row names an ACM resource.

### 8.1 CPU Layer

| Concern | Setting | Applied through | Applies when |
| --- | --- | --- | --- |
| Architecture | `spec.architecture` | BMH | Always |
| Virtualization | `spec.firmware.virtualizationEnabled` | BMH | BIOS = flags or profile |
| Hyperthreading (SMT) | `spec.firmware.simultaneousMultithreadingEnabled` | BMH | BIOS = flags or profile |
| NUMA, C-states, power profile | Vendor settings | `HostFirmwareSettings` | BIOS = profile |
| Confidential computing (TDX, SEV-SNP) | Vendor settings plus `bootMode` | `HostFirmwareSettings` | BIOS = profile and class declares it |
| Hugepages, CPU isolation | Kernel arguments | Ignition in the `InfraEnv` (RHCOS ISO, OS = B), `userData` (OS = C) or MachineConfig (OpenShift) | OS = B, C or D |

Verify: Redfish `Processors` and `status.hardware.cpu` agree on socket count, cores and model.

### 8.2 GPU Layer

GPUs need three things to be usable: firmware that can address them, an OS or platform that can drive them, and a way to expose them to workloads.

| Layer | What to do | Applied through | Applies when |
| --- | --- | --- | --- |
| **Hardware presence** | Verify count and model from Redfish (§5.3) and the OS report (§5.6) | BMaaS service | Always |
| **Firmware** | Enable IOMMU, SR-IOV and large MMIO / above-4G decoding | `HostFirmwareSettings` | BIOS = profile |
| **Driver** | Install the vendor driver | OS image with driver (OS = C, future) or GPU operator (OS = D) | OS = C or D |
| **Partitioning** | MIG or SR-IOV virtual functions | Driver tooling or operator configuration | Plan offers fractional GPUs |
| **Scheduling** | Device plugin and node labels | Kubernetes device plugin (OS = D) | OS = D |
| **Passthrough** | VFIO binding | OS configuration | Plan offers VM passthrough |

For OS = B (the RHCOS ISO), the service boots the machine but does not install GPU drivers either. RHCOS is meant to run the NVIDIA GPU Operator as an OpenShift node, not host-installed drivers. A GPU server for general use waits for OS = C.

For OS = A (no OS), the service **cannot** install drivers. State this plainly in the plan description: the tenant is responsible for the driver and for any GPU configuration above firmware level.

For OS = D, **GPU hosts are currently out of scope for tenant clusters**. The Sovereign Core cluster service does not expose GPU resources to tenants, and GPU hosts must have both plane enablement toggles OFF. The inference runbook is the exception: it uses a platform-owned compact cluster with at least one NVIDIA GPU bare metal node and the NVIDIA GPU Operator, not a tenant cluster. Where CaaS later supports tenant GPUs, use the device plugin pattern from the catalog `HardwareProfile` (`k8sIntegration.devicePluginOci`).

### 8.3 Storage Layer

| Concern | Setting | Applied through | Applies when |
| --- | --- | --- | --- |
| **Boot disk selection** | `spec.rootDeviceHints` (`deviceName`, `model`, `serialNumber`, `wwn`, `minSizeGigabytes`, `rotational`). In CaaS the root disk comes from `cloud_infra.yaml`. | BMH | OS = C or custom deploy. **Not used by a live ISO (OS = B).** |
| **Hardware RAID** | `spec.raid.hardwareRAIDVolumes` (level, size, disks, controller) | BMH | Controller supports it. iLO 5 does not (§2.2). |
| **Software RAID** | `spec.raid.softwareRAIDVolumes` | BMH | Controller lacks hardware RAID |
| **Data disks** | Left raw for the tenant, or formatted at first boot | Ignition (set in the `InfraEnv` for OS = B) or `userData` (OS = C) | OS = B or C |
| **Cluster storage** | Disks claimed by the storage operator (for example ODF) | Operator | OS = D |
| **Cleaning** | `spec.automatedCleaningMode` | BMH | Remove flow (§10.3) |

```yaml
spec:
  rootDeviceHints:
    serialNumber: "S6EVNX0W123456"     # stable, preferred over deviceName
  raid:
    hardwareRAIDVolumes:
      - name: boot-mirror
        level: "1"
        sizeGibibytes: 400
        numberOfPhysicalDisks: 2
        controller: "RAID.Slot.1-1"     # name as reported by the BMC
        rotational: false
```

Guidance:

* Use **stable identifiers** (serial number or WWN) in `rootDeviceHints`. `deviceName` such as `/dev/sda` can change between boots.
* Keep the **boot disks and data disks separate** in the class definition so the service can reason about each.
* RAID changes are applied in `Preparing`. Do not change them after provisioning without a rebuild.

### 8.4 Network Layer

| Concern | Setting | Applied through | Applies when |
| --- | --- | --- | --- |
| **Provisioning NIC** | `spec.bootMACAddress` | BMH | Always |
| **Inspection and deploy network** | `spec.preprovisioningNetworkDataName` | BMH | Static addressing on the provisioning network |
| **Tenant network** | `NMStateConfig` (CaaS, bonds, VLANs, static addresses) or `spec.networkData` | `NMStateConfig` or Secret (`nmstate` or cloud-init format) | OS = B, C |
| **IP allocation** | Reserved CIDRs and an allocation pool | Platform network configuration | Always |
| **BMC network** | Dedicated, isolated management network | Infrastructure | Always |

Rules:

* The tenant picks a published **network profile**. The Sovereign Core flow is flat today, and per-tenant VLAN or VRF isolation is a proposal. See the [golden pattern §7.5](bmaas_golden_pattern.md#75-tenant-networks).
* Allocate tenant addresses from a pool that **excludes** the Sovereign Core **Reserved IP CIDRs**. The CaaS runbook reports an error when a new cluster range overlaps a deployed one. Apply the same check at validation time.
* Keep the **BMC network separate** from tenant networks. Only the Metal3 and BMaaS service components reach it.
* For virtual media, ensure the BMC can reach the image server and the Ironic HTTP endpoint (add the address to the Ironic proxy certificate SANs).

---

## 9. Step 5 — Define the Service: Host Classes, Request, Roles and Wizard

BMaaS follows the CaaS shape. The service provider defines host classes and what may be offered. The tenant sends a request. A controller turns the request into ACM resources (and Metal3 resources for the gaps) and reports status.

### 9.1 Host Classes

A host class is created by an `AgentClassification` resource. It runs a **gojq** query against each agent's hardware inventory and applies the label `agentclassification.agent-install.openshift.io/node-class`. The resource lives in the `infraenv` namespace, and `labelKey` is fixed to `node-class`. Available inventory fields include `.cpu.count`, `.memory.physicalBytes` and `.gpus`.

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
  query: .cpu.count >= 32 and (.gpus | length) >= 5     # [ASSUMPTION] confirm VGA count on your hardware
---
# Standard compute class: no compute GPU, at least 32 cores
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

The structure (`apiVersion`, `kind`, `metadata.namespace: infraenv`, `spec.labelKey: node-class`, `spec.labelValue`, `spec.query`) follows the Sovereign Core AgentClassification documentation. Set `metadata.name` to the same value as `spec.labelValue`.

Rules:

* **Avoid overlapping queries.** An agent that matches two classes is ambiguous.
* VGA devices are detected as GPUs but are not compute GPUs. The documented pattern `(.gpus | length) < 2` means "no compute GPU". Check your hardware with `oc get agents -n infraenv -o json | jq '.items[].status.inventory.gpus | length'` before writing a GPU class.
* Check the result with `oc get agents -n infraenv --show-labels`, and the resource `status` (`matchedCount`, `errorCount`, `conditions`).
* The class label is what the service reads in Step 1, and what CaaS reads for cluster host classes.

Record each class in the catalog as a `HardwareProfile` so that sovereignty attributes travel with it.

### 9.2 The Request Resource

CaaS owns a `ClusterRequest`. BMaaS needs an equivalent that records one tenant request. **[PROPOSED]** The resource below is a design proposal, not an existing API. Its shape copies `ClusterRequest`: a spec that holds the validated parameters, and a status with a `phase` and `conditions`.

```yaml
apiVersion: sovereign.cloud.ibm.com/v1alpha1   # group as CaaS; version [PROPOSED]
kind: BareMetalRequest                      # [PROPOSED]
metadata:
  name: <serviceInstanceId>
  namespace: bmaas-service                  # [ASSUMPTION] CaaS creates its objects in its own namespace
spec:
  hostClass: gpu-4x
  count: 2
  biosProfile: gpu-inference
  os:
    mode: iso                               # none | iso | openshift-node
    iso: rhcos
  storage:
    raid: boot-mirror
  networkProfile: tenant-a-prod     # picked from provider-published profiles
status:
  phase: PreparingPrerequisites
  conditions: []
```

Each parameter is marked as changeable **in place**, needing a **restart**, or needing a **rebuild**. This schema is validated by the service before any host is reserved:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BMaaS request",
  "type": "object",
  "required": ["hostClass", "biosProfile", "osMode"],
  "properties": {
    "hostClass": {
      "type": "string",
      "description": "Value of the node-class label, from the provider-published list",
      "x-change": "rebuild"
    },
    "count": {
      "type": "integer", "minimum": 1, "maximum": 8, "default": 1,
      "x-change": "rebuild"
    },
    "biosProfile": {
      "type": "string",
      "enum": ["none", "flags", "virtualization", "gpu-inference", "gpu-training", "confidential"],
      "default": "none",
      "x-change": "restart"
    },
    "osMode": {
      "type": "string",
      "enum": ["none", "iso", "openshift-node"],
      "default": "iso",
      "x-change": "rebuild"
    },
    "osIso": {
      "type": "string",
      "description": "Value from the provider-published ISO list. Only rhcos is available today.",
      "enum": ["rhcos"],
      "default": "rhcos",
      "x-change": "rebuild"
    },
    "raid": {
      "type": "string",
      "enum": ["none", "boot-mirror", "data-raid10"],
      "default": "boot-mirror",
      "x-change": "rebuild"
    },
    "bmcAccess": {
      "type": "string",
      "enum": ["service-mediated", "delegated"],
      "default": "service-mediated",
      "x-change": "in-place"
    }
  },
  "allOf": [
    { "if": { "properties": { "osMode": { "const": "iso" } } },
      "then": { "required": ["osIso"] } },
    { "if": { "properties": { "hostClass": { "pattern": "^gpu" } } },
      "then": { "properties": { "biosProfile": { "enum": ["gpu-inference", "gpu-training", "confidential"] } } } }
  ]
}
```

Notes:

* Every free-form value that reaches a BMC, a BIOS setting or an ISO URL is replaced by an **enum** or a provider-published list. Tenants never supply a URL or a raw BIOS setting.
* Cross-field rules (for example *GPU class requires a GPU BIOS profile*) belong in the schema, so invalid requests are rejected before any host is reserved.

### 9.3 Service Behaviour

The controller moves each request through ordered phases, as CaaS does with `ClusterRequest`. **[PROPOSED]** phase names reuse the CaaS vocabulary where it applies. Requeue intervals in CaaS are 10, 30 or 60 seconds depending on the phase, and `Failed` is terminal.

| Phase | Provision | Verify | Remove |
| --- | --- | --- | --- |
| `PreChecking` | Validate the request, choose the hosts, write nothing | Enough free agents | n/a |
| `PreparingPrerequisites` | Reserve the chosen host (§5.4) | Label present, host free | Remove labels |
| `VerifyingHardware` | Redfish checks of identity, health and GPU count | All checks pass | n/a |
| `ApplyingFirmware` | **[GAP]** Write `HostFirmwareSettings` (Metal3 layer) | `status.settings` match | Write baseline profile |
| `ApplyingStorage` | **[GAP]** Write `spec.raid`, `rootDeviceHints` (Metal3 layer). Installation disk from `cloud_infra.yaml` `rootDisk` | Volumes visible | Clear RAID |
| `ApplyingNetwork` | Create an `NMStateConfig` for the host | NIC link and address | Delete resources, release address |
| `Installing` | Create the tenant `InfraEnv` and relabel the `BareMetalHost`, or hand to CaaS | `Agent` registered and BMH `Provisioned` | Relabel the host back to the base `InfraEnv`, delete the tenant `InfraEnv`, **[GAP]** trigger cleaning |
| `PostInstall` | Create tenant role bindings, optional BMC account | Login test | Delete account, rotate BMC password |
| `Deleting` | Teardown in the order of §10.3 | No resources left | n/a |

If any phase fails, the controller **rolls back the components it created**, and returns the host to the pool or quarantines it.

### 9.4 IAM Roles

Tenant access uses Account IAM. **[VERIFY]** how CaaS declares its roles, since a core service may ship them differently from a catalog product. The roles are:

| IAM role | Capabilities |
| --- | --- |
| `BMAAS_ADMIN` | Request and remove instances; change in-place parameters; manage BMC access mode |
| `BMAAS_OPERATOR` | Power on, power off, reboot, change boot device, change ISO |
| `BMAAS_VIEWER` | View status, inventory and metering only |

Role bindings are created by the tenant owner through the Sovereign Core tenant UI. No `iam-proxy` sidecar is required unless a console is shipped with the service. In that case use the sidecar decision framework from the Grafana golden pattern.

### 9.5 Service Experience: The Wizard

BMaaS needs more input than one click. The tenant must at least choose the **host class and the operating system**, and usually the disk and network layout. Model the experience on the **Cluster service wizard**, with two audiences:

**Service provider (system owner) wizard** — enables and publishes the service:

| Step | Content |
| --- | --- |
| **Overview** | Enable BMaaS. Show host classes, free and used machines. |
| **Host setup** | Choose host classes (`AgentClassification` labels). Choose the OS ISO list. Set plane enablement for each class (control plane, worker, or both off to hide it). |
| **Network profiles** | Define profiles (VLAN or VRF, address pool, gateway, DNS), reserved IP CIDRs, and which accounts may use each profile. |
| **Catalog publishing** | Publish the plans a tenant may select. |

**Tenant request flow** — one guided request:

| Step | Content |
| --- | --- |
| **Hardware** | Host class and count. Shows CPU, memory, GPU and disks from the class. |
| **Operating system** | None, OS ISO, or OpenShift node. The ISO selector lists only what the provider published. Today it shows CoreOS only. |
| **Disks and network** | RAID choice, network profile picked from a list, and access. The tenant does not type a CIDR. |
| **Review** | Plan summary and the in-place, restart and rebuild notes. |

After provisioning, the tenant needs a way to **reach the machine**. For an RHCOS ISO this is the console and, where the tenant supplied Ignition, SSH. Return the endpoint in the Query response (§10.2).

---

## 10. Step 6 — Lifecycle: Add, Query, Remove

### 10.1 Add

Add must be **idempotent by request identity** (BRK-01). A retried request finds the host already reserved under the same `flow-id` and continues from the last completed phase. It never reserves a second host.

The request object is named after the instance id taken from the CRN. A second provision call for the same id is answered `409 Conflict`. The API answers `202` with the operation id, and the Common Service Broker polls `last_operation` (`poll_after` 30 seconds, `polling_max` 3600).

For OS = D, CaaS creates a `ClusterRequest` in its own namespace. Map its failure reasons to errors in the BMaaS request:

| `ClusterRequest` reason | Meaning for BMaaS |
| --- | --- |
| `AgentExhausted` | Too few free agents of the requested class. Terminal. Report capacity, do not retry blindly. |
| `AgentNotFound` | Host not discovered. Transient, retried every 30 seconds. Check Redfish virtual media and the `infraenv` agent list. |
| `OSImagesNotFound` | No `ClusterImageSet` or OS image for the requested version. |
| `RequirementsNotMet` | Assisted Installer validations have not passed. The VIP subnet cannot be changed after creation. |
| `ACMInstallationFailed` | The install failed. Check assisted-service logs in `multicluster-engine`. |
| `AgentCleanupInProgress` | The previous tenant's agents are still being reclaimed. |
| `DeletionFailed`, `DNSDeletionFailed` | Teardown stopped. Check the finalizer. |

On success CaaS returns `dashboard_url`, `initial_admin_name` and `initial_admin_password` in the `last_operation` extensions. **BMaaS differs:** return BMC and machine access by reference to Vault, not inline. The broker already has a Vault client.

### 10.2 Query

One status surface per instance (BRK-02). Build it from Metal3 and Redfish together. "Provisioned" is not the same as "working".

| Field | Source |
| --- | --- |
| Request, parameters, version | BMaaS service |
| Host name, class | `BareMetalHost` name, agent `node-class` label |
| Provisioning state | `Agent` conditions and the BMH `status.provisioning.state` |
| Operational status, error | `status.operationalStatus`, `errorType`, `errorMessage` |
| Power state | `status.poweredOn`, Redfish `PowerState` |
| BIOS profile and drift | `HostFirmwareSettings.status.settings` against the profile |
| Firmware versions | `HostFirmwareComponents.status` |
| Hardware summary | `Agent.status.inventory` |
| GPU count and health | Redfish `Processors` and `PCIeDevices` |
| Disk and RAID health | Redfish `Storage` |
| Last change | Flow record |
| Service health and duration | CaaS exposes `sov_caas_service_broker_{current, operations_in_progress, success_total, failure_total, operation_duration_seconds}`. BMaaS uses `sov_bmaas_service_broker_*`, labelled by `operation` and `failure_reason` **[PROPOSED]** names |

**Health gate** for `Ready`: host `Provisioned`, `operationalStatus: OK`, Redfish `Status.Health: OK`, expected GPU count present, and (for OS = B) the host registered as an agent or reachable on the tenant network.

### 10.3 Remove

Removal is where most BMaaS leaks happen. Data, firmware settings, accounts, network entries and billing must not survive.

Ordered teardown:

1. **Retention window and optional final backup** if the plan defines one. Tenant data on local disks is lost on removal, so say so in the service description.
2. **Power down** the host gracefully, then unbind it: relabel the `BareMetalHost` back to the base `InfraEnv` and delete the tenant `InfraEnv`. **[VERIFY]** that ACM clears the image and reboots the host into the base discovery ISO.
3. **Clean disks.** Enclave creates hosts with `automatedCleaningMode: disabled`, so the service must explicitly set `automatedCleaningMode: metadata` at minimum (a **[GAP]** change on the BMH). Metadata mode removes partition metadata and does **not** securely erase data blocks. **[VERIFY]** For tenants with a data sanitization requirement, add a secure-erase or cryptographic-erase step (for example self-encrypting drive key reset) and record its evidence. Mark this as an open decision until the platform standard is agreed.
4. **Reset firmware** to the class baseline (§6.5).
5. **Revoke access.** Delete delegated BMC accounts, rotate the BMC password, delete `userData` and `networkData` Secrets, remove IAM role bindings for the instance.
6. **Release network.** Return the address to the pool.
7. **Orphan check.** Confirm no Secrets, labels, role bindings or address allocations remain.
8. **Return the host** to the pool. A host that ran an OS ISO is no longer a discovered agent, so boot the base discovery ISO again (relabel the `BareMetalHost` to the base `InfraEnv`) and wait until the agent reappears with its `node-class` label, then remove the reservation labels. CaaS uses a fixed order that BMaaS follows: mark the agents `requires-cleanup` first (removing reservation annotations and binding labels), wait for the managed cluster, namespace, DNS and address to be released, wait until the agent has finished `reclaiming-rebooting`, then remove the mark. Reclaim reboots the agent into the discovery ISO. It does not wipe tenant disks. For OS = D, wait for **agent reclamation** to complete first. **Known defect:** after a tenant cluster is deleted, agents may not be released, and Day 2 rediscovery can fail. The symptom is a `BareMetalHost` in `infraenv` with `spec.online: false` while `oc get agents -n infraenv` returns nothing. Check for this before returning the host to the pool, and follow the Day 2 agent procedure in the references.
9. **Close records.** Stop metering, close the configuration item and issue the removal evidence. CaaS meters with point-in-time measures (cluster, nodes, CPU cores, memory, GPU count): an event at provision, an hourly event, and a removal event with every measure set to 0. BMaaS can use the same model, with host, CPU, memory and GPU measures.

### 10.4 The Hard Parts

Provisioning is the easy part. The platform team identified three areas that need the most design attention:

| Area | Why it is hard | Where this pattern addresses it |
| --- | --- | --- |
| **Storage** | Disk roles (boot, data, storage node) are decided late, and RAID and cleaning are destructive. | §8.3, §10.3 |
| **Network isolation** | Tenant networks, the BMC network and the provisioning network must stay separate across the host's whole life. | §8.4, §7.2 |
| **Lifecycle** | Day 2 changes, firmware drift, agent release and reuse are harder than first deployment. | §6.5, §10.2, §10.3 |

Do not defer these to a later phase: the Add flow fixes the storage and network model that every later change depends on.

---

## 11. Final Configuration Reference

Three complete examples, one per common plan. Replace placeholders with site values. Namespace, label and Secret names are illustrative.

### 11.1 `bmaas-raw`: no BIOS, no OS

The host stays registered and reserved. It is the Metal3-layer object that ACM host registration created (§5.2), but it carries no `infraenvs.agent-install.openshift.io` label, so ACM does not mount an ISO. The tenant installs its own OS.

```yaml
apiVersion: metal3.io/v1alpha1
kind: BareMetalHost
metadata:
  name: node04
  namespace: infraenv
  labels:
    bmaas.sovereign-core.ibm.com/service-instance-id: "<serviceInstanceId>"   # [ASSUMPTION]
    bmaas.sovereign-core.ibm.com/flow-id: "<flowId>"                           # [ASSUMPTION]
spec:
  online: true
  architecture: x86_64
  bootMode: UEFI
  bootMACAddress: "aa:bb:cc:dd:ee:04"
  bmc:
    address: redfish-virtualmedia+https://10.20.0.57/redfish/v1/Systems/1
    credentialsName: node04-bmc-secret
  automatedCleaningMode: metadata
  # no image, no customDeploy: machine is reserved and powered, tenant installs its own OS
```

### 11.2 `bmaas-gpu-os`: GPU BIOS profile with an OS ISO

A host of class `gpu-4x` with a GPU firmware profile, booted from the RHCOS ISO. The firmware profile is a **[GAP]** item (Metal3 layer, route B of §6) and is applied **before** the host is bound to the tenant `InfraEnv`. The ISO binding is an ACM operation.

```yaml
# 1. [GAP] Firmware profile, applied while the host is in Preparing
apiVersion: metal3.io/v1alpha1
kind: HostFirmwareSettings
metadata:
  name: nodegpu01
  namespace: infraenv
spec:
  settings:
    # Illustrative names. Replace with the names reported by your vendor.
    ProcVirtualization: Enabled
    SriovGlobalEnable: Enabled
    MmioAbove4Gb: Enabled
    SysProfile: PerfOptimized
---
# 2. ACM: the tenant ISO
apiVersion: agent-install.openshift.io/v1beta1
kind: InfraEnv
metadata:
  name: bmaas-<serviceInstanceId>
  namespace: infraenv
spec:
  cpuArchitecture: x86_64
  imageType: minimal-iso
  sshAuthorizedKey: "<public key>"
  agentLabels:
    sovereign-core.ibm.com/flow-id: "<flowId>"          # [ASSUMPTION]
  pullSecretRef:
    name: pullsecret
  nmStateConfigLabelSelector:
    matchLabels:
      infraenvs.agent-install.openshift.io: bmaas-<serviceInstanceId>
---
# 3. The host. Registered by ACM host inventory; the label is the binding to the ISO.
apiVersion: metal3.io/v1alpha1
kind: BareMetalHost
metadata:
  name: nodegpu01
  namespace: infraenv
  labels:
    infraenvs.agent-install.openshift.io: bmaas-<serviceInstanceId>   # ACM sets the ISO from this
    bmaas.sovereign-core.ibm.com/service-instance-id: "<serviceInstanceId>"   # [ASSUMPTION]
    bmaas.sovereign-core.ibm.com/flow-id: "<flowId>"                           # [ASSUMPTION]
  annotations:
    inspect.metal3.io: disabled
spec:
  architecture: x86_64
  bootMode: UEFISecureBoot
  bootMACAddress: "aa:bb:cc:dd:ee:11"
  bmc:
    address: idrac-virtualmedia+https://10.20.0.61/redfish/v1/Systems/System.Embedded.1
    credentialsName: nodegpu01-bmc-secret
  rootDeviceHints:                                      # [GAP] Metal3 layer
    serialNumber: "S6EVNX0W654321"
  raid:                                                 # [GAP] Metal3 layer
    hardwareRAIDVolumes:
      - name: boot-mirror
        level: "1"
        sizeGibibytes: 400
        numberOfPhysicalDisks: 2
        controller: "RAID.Slot.1-1"
  automatedCleaningMode: metadata                       # [GAP] Enclave default is disabled
  # no spec.image: ACM sets it from the InfraEnv
```

Dell iDRAC hosts use `idrac-virtualmedia`, not `redfish-virtualmedia` (§2.2). **[VERIFY]** that the ACM abstraction accepts the iDRAC scheme.

### 11.3 `bmaas-ocp-node`: OpenShift worker through CaaS

The host is registered in `infraenv`, as the cluster service expects. The base `InfraEnv` supplies the discovery ISO, the metal operator boots it over Redfish virtual media, the host registers as an Assisted Installer **agent**, and an `AgentClassification` applies the `node-class` label that the cluster service host class selects on. No BMaaS image is set. CaaS installs the node.

```yaml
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

After discovery, confirm the agent exists and carries the label:

```bash
oc get agents -n infraenv --show-labels
```

The `bmaas.sovereign-core.ibm.com/service-instance-id` label is a BMaaS convention and is not read by CaaS. **[ASSUMPTION]**

### 11.4 Where the Code Lives

BMaaS is a core service, so it is **not** a catalog package and does not use the `components/software` layout of the Grafana example. **[ASSUMPTION]** It follows the CaaS layout:

```
bmaas-service/                # [PROPOSED] repository name to be agreed
├── api/                      # service API, called by the Common Service Broker
├── controller/               # reconciles BareMetalRequest into ACM resources (InfraEnv, NMStateConfig, labels) and, for the gaps, Metal3 resources
├── crds/                     # BareMetalRequest [PROPOSED]
├── config/
│   ├── host-classes/         # AgentClassification examples
│   ├── bios-profiles/        # per vendor and model, versioned
│   └── iso-catalog/          # approved ISOs, kept in step with osImages
├── charts/                   # Helm chart in the namespace of the service
└── README.md
```

---

## 12. Checklist Summary

Use this checklist when building or onboarding the bare metal service.

### Evaluation Phase

* Inventory the pool: vendor, model, BMC scheme, firmware version, Redfish support.
* Confirm that every machine has a Redfish BMC. IPMI-only systems are not supported.
* Choose the boot method: virtual media (the Sovereign Core default) or iPXE.
* Define host classes and map each to a `HardwareProfile` and an `AgentClassification` query.
* Decide which plans are offered (BIOS decision × OS decision).
* Decide the BMC access model: service-mediated or delegated.
* Confirm the pool inventory is `cloud_infra.yaml` `discovery_hosts` on the Landing Zone, and how the service reaches the ACM APIs on the management cluster (and the metal operator for the gaps).
* Decide how BIOS, RAID and disk cleaning are reached, since ACM does not expose them (§6, §2.7).
* Decide who owns the OS ISOs and package repositories and holds the licences. In Sovereign Core this is the MSP.
* Confirm that today's only OS ISO is CoreOS (RHCOS) and what a tenant can do with it.

### Design Phase

* Write a BIOS profile per vendor and model, and a baseline profile for reset.
* Decide RAID layout and `rootDeviceHints` for each class.
* Decide the approved ISO list and keep it in step with `AgentServiceConfig.spec.osImages` and `ClusterImageSet`.
* Allocate tenant address pools outside the Reserved IP CIDRs, and isolate the BMC network.
* Decide the data sanitization level required on removal.
* Define IAM roles and the role-to-action mapping.
* Design the provider wizard and the tenant request flow (§9.5).
* Define the `BareMetalRequest` resource, phases and failure reasons (§9.2, §9.3).

### Implementation Phase

* Add machines to `cloud_infra.yaml` and run `./bootstrap.sh --step discovery`. Verify the `BareMetalHost`, `NMStateConfig`, `InfraEnv` and agents.
* Create the `AgentClassification` resources and verify the labels.
* Implement the Redfish verification and the selection algorithm.
* Implement `HostFirmwareSettings` validation against `FirmwareSchema` (the **[GAP]** route chosen in §6).
* Implement the phase order, rollback and idempotent reservation in the controller.
* Expose service metrics in the style of the CaaS metrics, and add alerts and a runbook in the style of the CaaS alerts runbook.
* Register the service with the Common Service Broker.

### Validation Phase

* Provision each plan end to end on each vendor in the pool.
* Confirm a GPU host reports the expected GPU count from the OS discovery report (§5.6) and, where the vendor supports it, through Redfish.
* Confirm the discovery OS and its SSH access are removed, and the host cleaned, before it returns to the pool.
* Confirm BIOS settings match the profile after provisioning, and the baseline after removal.
* Confirm a second request during provisioning does not reserve the same host.
* Remove an instance and confirm no accounts, Secrets, labels, addresses or role bindings remain, and that the host is rediscovered as an agent.
* Confirm the BMC password was rotated after a delegated-access instance.
* Simulate **capacity exhaustion** and confirm a clear failure.
* Simulate a **BMC failure** mid-provision and confirm rollback and quarantine.

---

## 13. Source Basis and Open Questions

This draft was prepared from the following sources:

| Source | Used for |
| --- | --- |
| Grafana golden pattern (`docs/golden-pattern/grafana/grafana_case.md`) | Document structure and style |
| Service Lifecycle Golden Patterns (L0 brokered lifecycle) | Lifecycle states, BRK patterns, request schema conventions |
| *Provision Cluster, Sov Core v1.0.0* runbook notes | Agent classification, plane enablement, reserved CIDRs, reclamation, agent exhaustion |
| *Enable Inferencing Services* runbook notes | GPU node and compact cluster requirements |
| `sovereign-core-catalog-internal` (schemas and the `otc-bms-gpu4` hardware profile) | `HardwareProfile` fields |
| Red Hat Sovereign Enclave, `rh-ecosystem-edge/enclave`, `stable` branch (`docs/DEPLOYMENT_GUIDE.md`, `docs/ArchMap.png`, `playbooks/07-configure-discovery.yaml`, `playbooks/templates/baremetalhost.yaml.j2`, `operators/multicluster-engine/configure_asc.yaml`) | The layering (ACM API above, metal operator below), the BMH template and its defaults, `InfraEnv`, real `discovery_hosts` field names, `osImages` shape, Metal3 on the Landing Zone |
| Upstream Metal3 documentation, *Booting from Live ISO* and the `bmh_live_iso` design | `BareMetalHost`, firmware resources, BMC addressing, state machine, the `live-iso` image format |
| `openshift/assisted-service`, `bmh_agent_controller.go` | The BMH controller that sets `spec.image.url`, `format: live-iso` and `online: true` from the `InfraEnv` |
| `kubernetes-sigs/node-feature-discovery`, `source/pci/utils.go` and the worker configuration reference | PCI sysfs discovery without a driver, class whitelist, label format |
| IBM Docs: cluster service, provisioning clusters, `AgentClassification`, Day 2 agents, cluster troubleshooting, preinstallation tool (see §14) | Cluster service wizard, `AgentClassification` CR and query language, `cloud_infra.yaml` `discovery_hosts`, discovery step, GPU limitation, VIP CIDR rules, agent release defect, `BareMetalHost` in `infraenv` |
| Public `IBM/SovereignCore` repository, `runbooks/alerts/cluster-as-a-service-alerts-runbook.md` | The CaaS shape: ACM Service Broker (controller and API), `ClusterRequest` phases, failure reasons, `sov_caas_service_broker_*` metrics, `AgentServiceConfig` and `ClusterImageSet` |
| IBM Community blog, *Sovereign Core bare metal deploy* (2026-05-20) | Metal3 baremetal-operator, Ironic, Redfish virtual media, Redfish-only BMCs, three-network model |
| *Troubleshooting T11* in the watsonx install runbook | `ClusterRequest` flow and failure conditions |
| Design discussion with the Sovereign Core platform team (2026-12-08), transcript and Landing Zone diagram, and written answers of 2026-12-09 |  BMaaS as a core service built on CaaS, Landing Zone and metal operator role, `cloud_infra.yaml`, ISO drop-in as the first step, OS choice with only CoreOS today, OS-based GPU discovery, MSP ownership of repositories and licences, wizard-style experience, phased scope |

**What is confirmed.** The Enclave source confirms the layering that the platform team described: CaaS uses the **ACM API**, ACM and the Enclave abstraction use the **metal operator and Ironic**, and Ironic uses Redfish. It also confirms that Metal3 inspection and automated cleaning are disabled on every host, and that Enclave treats `cloud_infra.yaml` as a one-time registration route with ACM as the route for day 2. IBM documentation and the IBM Community blog confirm that Sovereign Core installs bare metal through the Metal3 baremetal-operator and Ironic. BMC addresses use `redfish-virtualmedia+https://`. Machines listed under `discovery_hosts` in `cloud_infra.yaml` become `BareMetalHost`, `NMStateConfig` and `InfraEnv` resources through `./bootstrap.sh --step discovery` and are discovered as Assisted Installer **agents** in ACM. `AgentClassification` resources in `infraenv` label agents with `node-class` from gojq queries. The public CaaS alerts runbook confirms the ACM Service Broker structure and the `ClusterRequest` phases.

**Compared with the ACM Service Broker.** The CaaS service is the ACM Service Broker. The `BareMetalRequest` proposal was compared with its `ClusterRequest` code. The table shows what matches, where BMaaS must differ, and what CaaS needs.

| Item | CaaS (confirmed in the code) | BMaaS | Result |
| --- | --- | --- | --- |
| Resource | `ClusterRequest`, group `sovereign.cloud.ibm.com/v1`, short name `clreq`, status subresource, finalizer, named by instance id | `BareMetalRequest` in the same group | Matches. Name and version stay **[PROPOSED]** |
| Phases | 11 phases, `Failed` terminal, requeue 10 to 60 seconds | Reuse `PreChecking`, `PreparingPrerequisites`, `Complete`, `Deleting`, `Failed`. Add `VerifyingHardware`, `ApplyingFirmware`, `ApplyingStorage`, `ApplyingNetwork` | Matches, with additions |
| Selection | `node-class` label, approved, unbound, `known-unbound`, no `requires-cleanup`, not reserved. Read-only `PreChecking`, then all-or-nothing reserve with rollback | Same, plus Redfish verification and quarantine | Matches, with additions |
| Reservation | Annotations that expire after 10 minutes | A durable label, `bmaas.sovereign-core.ibm.com/service-instance-id` | **Differs by necessity** |
| Exclusion | Only `requires-cleanup` and a live reservation | CaaS must also skip hosts with the BMaaS label | **Needs a CaaS change**: one more `DoesNotExist` expression in host selection |
| Removal | Mark `requires-cleanup`, wait for `reclaiming-rebooting`, then unmark. Disks are not wiped | Same order, then add disk cleaning and firmware reset | Matches, with **[GAP]** additions |
| Metal3, BIOS, power | None. The broker never calls Metal3 | Route B would be its first use and needs new RBAC | Confirms the **[GAP]** items |
| API | Open Service Broker v2, async, `202`, `last_operation` (`poll_after` 30, `polling_max` 3600), `409` on a duplicate id, `404` on delete of an unknown id, JWT validated by the service | Same contract | Matches |
| Host classes | `/v1/agent_classifications` and `hostCategoryConfig` (`id`, `agentClass`) | Same | Matches. No new API |
| Credentials | Administrator password returned inline in `last_operation` | Return access by reference to Vault | **Differs by choice** |
| Metrics | `sov_caas_service_broker_*` | `sov_bmaas_service_broker_*` | Matches. Names **[PROPOSED]** |
| Metering | Point-in-time measures through the metering client. Provision, hourly, removal with all measures 0 | Same model with host, CPU, memory, GPU | Matches |
| Failure reasons | `AgentExhausted`, `AgentNotFound`, `OSImagesNotFound`, `RequirementsNotMet`, `ACMInstallationFailed`, `AgentCleanupInProgress`, `DeletionFailed`, `DNSDeletionFailed` | Reuse, add Redfish, firmware and storage reasons | Matches, with additions |
| Namespace | The service's own namespace (`acm-service-broker`) | Own namespace, name **[ASSUMPTION]** | Matches in kind |
| IAM role names | Not found in the broker repository | `BMAAS_ADMIN`, `BMAAS_OPERATOR`, `BMAAS_VIEWER` | Still **[VERIFY]** |

**What is not confirmed.** The Account IAM role names that CaaS declares, where the BMaaS service lives (a second controller in the CaaS service or a separate deployment), and every BMaaS behaviour that has no CaaS counterpart (Redfish verification, BIOS, RAID, disk cleaning, quarantine). These stay **[PROPOSED]**, **[ASSUMPTION]**, **[VERIFY]** or **[GAP]**.

**Answered by the platform team (2026-12-09).** Four open questions were answered. The answers are folded into the sections shown, and the questions below keep only what is left.

| Question | Answer | Where used | Status |
| --- | --- | --- | --- |
| Can a plain RHCOS live ISO be mounted for a tenant? | In theory yes. This is how tenant OpenShift clusters on bare metal are provisioned: RHCOS is provisioned onto the bare metal first. | §7.3 | Answered. The ISO ACM serves includes the Assisted agent. A truly plain ISO is a Metal3-layer **[GAP]** item. |
| Does Metal3 on the Landing Zone support `live-iso`? | Explain what `live-iso` is, or find the answer in the Enclave codebase. | §2.0, §7.3 | **Answered from the code.** Enclave does not set the format itself. The Assisted BMH controller sets `format: live-iso` for every discovery ISO, so it already works on the Landing Zone. |
| How does GPU discovery work if RHCOS is the only OS? | Not done today. Expected to be the same as on any Linux OS: install a GPU driver first, then run a CLI. Reference: the NFD internal logic. | §5.6, §5.7 | Answered. NFD reads PCI sysfs and needs **no driver** for presence and model. A driver is needed only for health, memory and partitioning. |
| Can a host be in both the CaaS and BMaaS pools? | In theory yes. Once allocated to BMaaS it needs a label so that CaaS excludes it from the OpenShift provisioning pool. | §7.4 | Answered. CaaS must be changed to honour the label **[PROPOSED]**. |

**What still needs confirmation** from the platform team before this document is published:

1. **CaaS source.** Done. See the comparison table above. What is left is the Account IAM role names and the CaaS change in question 9.
2. **Where BMaaS lives.** Confirm that BMaaS is added as a core service next to CaaS, its repository, namespace, and how it registers with the Common Service Broker.
3. **Sovereign Core and Enclave.** The Landing Zone, `cloud_infra.yaml` `discovery_hosts`, the `infraenv` namespace, `redfish-virtualmedia+https://` BMC addresses, `AgentServiceConfig.spec.osImages` and `ClusterImageSet` all match the Red Hat Sovereign Enclave source. Confirm that Sovereign Core installs and extends Enclave, which Enclave release it uses, and where IBM changes it.
4. **BIOS, RAID and cleaning gap** (§2.7, §6). ACM exposes none of these. Choose route A, B or C. Confirm the Metal3 release on the Landing Zone (which of `HostFirmwareSettings`, `HostFirmwareComponents` and `customDeploy` exist; `live-iso` is already in use, see §7.3), and whether `Preparing` applies firmware and RAID settings when inspection and automated cleaning are disabled.
5. **Per-tenant `InfraEnv`.** Confirm that one `InfraEnv` per tenant instance is supported in `infraenv`, that ACM re-links a `BareMetalHost` when its label changes, that it clears the image and reboots into the base ISO on removal, and how `NMStateConfig` selectors work for tenant networks.
6. **OS ISO catalog.** A plain RHCOS live ISO can in theory be mounted (answered, §7.3). Still open: `osImages` is keyed by OpenShift version, so confirm how an MSP adds a non-OpenShift ISO such as RHEL, and whether a persistent OS install to disk is possible without building a cluster.
7. **GPU discovery tooling.** Presence and model come from PCI sysfs, as in NFD (answered, §5.7). Still open: confirm the sysfs read and the agent `.gpus` list agree on the target hardware, which driver and container image the service uses for health checks (`nvidia-smi`) and from which MSP-owned registry, and where the report is stored (§5.6).
8. **`cloud_infra.yaml` schema.** The field names in §5.2 come from Enclave. Confirm they are the same in the Sovereign Core preinstallation tool, and how a BMaaS machine is marked as **not** available to CaaS.
9. **Pool separation.** A host can be in both pools and is allocated to one at a time (answered, §7.4). Still open: which label CaaS will honour as the exclusion marker, who changes CaaS to read it, and how the two services avoid taking the same host at once.
10. **Reaching the layers.** Confirm how the BMaaS service reaches the ACM APIs on the management cluster, the metal operator on the Landing Zone for the gaps, and the BMC network for the Redfish checks.
11. **Data sanitization standard** for removal (§10.3), including whether crypto-erase is in scope.
12. **BMC access model** the platform is willing to support (§7.2).
13. **Flow identity and instance labels** (§4.4, §11) and whether hosts and agents may carry them.
14. **Wizard.** Confirm how the Cluster wizard is built, so the BMaaS provider wizard can reuse it (§9.5).
15. **Windows images.** Confirm whether Windows is in scope and which image tooling is supported (§7.3).
16. **Reference hardware.** Capture the server specifications of the Sovereign Core bare metal environment (devit88), or of vendor-supplied reference servers, so the host classes in §5.1 are based on a real machine.
17. **Related prior art.** Enclave ships experiences and plugins (`osac`, `cnv`, `nvidia-gpu`, `odf`, `lvms`) for tenant orders, virtualization, GPU, and storage on top of the managed cluster. Confirm whether any of them is in scope for BMaaS stage 4 or the OS = D layers.

---

## 14. References

* [Red Hat Sovereign Enclave, `stable` branch](https://github.com/rh-ecosystem-edge/enclave/tree/stable)
* [Enclave deployment guide: Discovering new nodes](https://github.com/rh-ecosystem-edge/enclave/blob/stable/docs/DEPLOYMENT_GUIDE.md)
* [Managing bare metal hosts with Red Hat ACM (central infrastructure management)](https://docs.redhat.com/en/documentation/red_hat_advanced_cluster_management_for_kubernetes/2.15/html/clusters/cluster_mce_overview#cim-intro)
* [Metal3 BareMetalHost API (lowest layer)](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [Metal3 supported hardware](https://book.metal3.io/bmo/supported_hardware.html)
* [Metal3 user guide: Booting from Live ISO](https://book.metal3.io/bmo/live-iso)
* [Metal3 design: boot-iso API for BareMetalHost](https://github.com/metal3-io/metal3-docs/blob/main/design/baremetal-operator/bmh_live_iso.md)
* [Assisted Installer: BMH agent controller](https://github.com/openshift/assisted-service/blob/master/internal/controller/controllers/bmh_agent_controller.go)
* [Node Feature Discovery](https://github.com/kubernetes-sigs/node-feature-discovery)
* [Node Feature Discovery: PCI source](https://github.com/kubernetes-sigs/node-feature-discovery/blob/master/source/pci/utils.go)
* [Node Feature Discovery: worker configuration reference](https://kubernetes-sigs.github.io/node-feature-discovery/stable/reference/worker-configuration-reference.html)
* [Metal3 provisioning state machine](https://github.com/metal3-io/baremetal-operator/blob/main/docs/BaremetalHost_ProvisioningState.dot)
* [OpenShift bare metal configuration (HostFirmwareSettings, FirmwareSchema)](https://docs.redhat.com/en/documentation/openshift_container_platform/4.11/html/post-installation_configuration/post-install-bare-metal-configuration)
* [DMTF Redfish specification](https://www.dmtf.org/standards/redfish)
* [Sovereign Core Identity and Access Management](https://www.ibm.com/docs/en/sovereign-core/1.2.0?topic=started-identity-access-management)
* [Sovereign Core: Installing the cluster service (1.1.0)](https://www.ibm.com/docs/en/sovereign-core/1.1.0?topic=service-installing-cluster)
* [Sovereign Core: Provisioning clusters (1.1.0)](https://www.ibm.com/docs/en/sovereign-core/1.1.0?topic=service-provisioning-clusters)
* [Sovereign Core: Configuring AgentClassification resources (1.0.0)](https://www.ibm.com/docs/en/sovereign-core/1.0.0?topic=service-configuring-agentclassification-resources)
* [Sovereign Core: Running the preinstallation tool (1.1.0)](https://www.ibm.com/docs/en/sovereign-core/1.1.0?topic=prerequisites-running-preinstallation-tool)
* [Sovereign Core: Managing bare metal servers as ACM agents, Day 2 (1.2.0)](https://www.ibm.com/docs/en/SSCYBM3_1.2.0/Installation/baremetal-agents-day2.html)
* [Sovereign Core: Cluster and infrastructure troubleshooting (1.0.0)](https://www.ibm.com/docs/en/SSCYBM3_1.0.0/TS/cluster-and-infrastructure-issues.html)
* [IBM/SovereignCore: Cluster as a Service alerts runbook](https://github.com/IBM/SovereignCore/blob/main/runbooks/alerts/cluster-as-a-service-alerts-runbook.md)
* [IBM Community: Sovereign Core bare metal deployment](https://community.ibm.com/community/user/blogs/piotr-godowski1/2026/05/20/ibm-sovereign-core-bare-metal-deploy)
* [IAM Integration Golden Pattern: Grafana case study](https://github.com/IBM/sovereign-core-catalog/blob/main/docs/golden-pattern/grafana/grafana_case.md)
