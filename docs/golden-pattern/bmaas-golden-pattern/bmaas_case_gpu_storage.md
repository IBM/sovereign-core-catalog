# Bare Metal as a Service Golden Pattern for Sovereign Core

## Case Study: GPU and Storage Layers — Discover Accelerators, Tune Firmware, Lay Out Disks and Network

> **Audience:** Sovereign Core platform engineers who implement the **GPU, storage and network layers** of Bare Metal as a Service (BMaaS), on top of any OS outcome.  
> **Goal:** Provide a practical, step-by-step guide on how to count and identify GPUs without a driver, apply a GPU firmware profile, define the disk and RAID layout, and keep the network layers isolated, for stages 2 and 3 of the BMaaS delivery plan.

`Companion cases: this is a variant of the main pattern. Host classes, Redfish verification, host selection, the request resource, IAM roles, the wizard and the shared lifecycle are in bmaas_golden_pattern.md and are not repeated here. Related variants: OS ISO (bmaas_case_os_iso.md) and no OS (bmaas_case_no_os.md).`

> **Status: DRAFT for review.** BMaaS is a core Sovereign Core service. Items that still need confirmation are marked **[PROPOSED]**, **[ASSUMPTION]** or **[VERIFY]**. Gaps in the platform are marked **[GAP]**. Open questions are listed in [§11](#11-open-items).

---

## Table of Contents

1. [Overview](#1-overview)
2. [Platform Capabilities](#2-platform-capabilities)
3. [What We Are Building](#3-what-we-are-building)
4. [Step 1 — Discover GPUs Without a Driver](#4-step-1--discover-gpus-without-a-driver)
5. [Step 2 — Apply a GPU BIOS Profile](#5-step-2--apply-a-gpu-bios-profile)
6. [Step 3 — Define the Storage Layer](#6-step-3--define-the-storage-layer)
7. [Step 4 — Define the Network](#7-step-4--define-the-network)
8. [Step 5 — Drivers, Partitioning and Scheduling](#8-step-5--drivers-partitioning-and-scheduling)
9. [Final Configuration Reference](#9-final-configuration-reference)
10. [Checklist Summary](#10-checklist-summary)
11. [Open Items](#11-open-items)
12. [References](#12-references)

---

## 1. Overview

The main pattern decides **which hardware, BIOS or no BIOS, OS or no OS**. The answers also decide how four layers are provisioned: CPU, GPU, storage and network. This case covers the GPU, storage and network layers. The CPU layer needs only the portable BIOS flags in the main pattern.

Every layer follows one rule: **declare it in the request, apply it through ACM where ACM exposes it, otherwise through Metal3 (the [GAP] items), and verify it from the host or the BMC.**

| Layer | Mostly applied through | Stage |
| --- | --- | --- |
| GPU presence and model | Assisted agent inventory and PCI sysfs | 3 |
| GPU firmware | `HostFirmwareSettings` **[GAP]** | 3 |
| Storage | `spec.raid`, `rootDeviceHints`, cleaning **[GAP]** | 2 |
| Network | `NMStateConfig` (ACM), reserved CIDRs | 2 |

---

## 2. Platform Capabilities

For more information see:

* [Node Feature Discovery: PCI source](https://github.com/kubernetes-sigs/node-feature-discovery/blob/master/source/pci/utils.go)
* [Metal3 BareMetalHost API](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [Red Hat Sovereign Enclave (`stable` branch)](https://github.com/rh-ecosystem-edge/enclave/tree/stable)

### 2.1 What the Platform Gives You

| Capability | Object or source | Gap |
| --- | --- | --- |
| Inventory including GPUs | `Agent.status.inventory` (`.cpu`, `.memory`, `.disks`, `.gpus`) | No |
| Class by GPU count | `AgentClassification` query on `.gpus` | No |
| GPU firmware settings | `HostFirmwareSettings`, `FirmwareSchema` | **[GAP]** |
| RAID | `BareMetalHost.spec.raid` | **[GAP]** |
| Boot disk selection | `spec.rootDeviceHints` (not used by a live ISO) | **[GAP]** |
| Disk cleaning | `spec.automatedCleaningMode` (Enclave default: `disabled`) | **[GAP]** |
| Tenant network | `NMStateConfig` | No |
| GPU in tenant clusters | Not exposed by CaaS today | Out of scope |

### 2.2 What the Platform Team Said (2026-12-09)

* GPU discovery from a running OS is not done today. The expectation is the usual Linux approach: install a driver, then run a CLI.
* The reference is the internal logic of Node Feature Discovery (NFD).
* NFD reads PCI sysfs. **Presence and model need no driver.** A driver is needed only for health, memory and partitioning (see [§4](#4-step-1--discover-gpus-without-a-driver)).

---

## 3. What We Are Building

GPU, storage and network settings are part of the request. The service applies them before the host is bound to an ISO and checks them after.

```mermaid
flowchart TD
    A[Request with GPU, storage and network settings] --> D[Discover: agent .gpus and PCI sysfs]
    D --> C{Count and model match the class?}
    C -- No --> Q[Quarantine host]
    C -- Yes --> F[GAP: apply GPU BIOS profile]
    F --> S[GAP: apply RAID and root device]
    S --> N[Apply NMStateConfig; check CIDRs]
    N --> B[Bind to OS outcome: ISO, no OS or CaaS]
    B --> V[Verify GPU count, volumes, link and address]
```

| Component | Role |
| --- | --- |
| **BMaaS service** **[PROPOSED]** | Validates the settings, applies them in order, verifies them. |
| **Assisted agent** | Reports the inventory, including `.gpus`. |
| **Metal operator and Ironic** | Apply firmware and RAID in `Preparing` **[VERIFY]**. |
| **Redfish BMC** | Read-only checks of GPUs, storage and NICs. |

### Delivery stages covered

| Stage | Scope | Sections |
| --- | --- | --- |
| **2. Disks and network** | Disk layout, RAID, network, storage-heavy machines | §6, §7 |
| **3. GPU and tuning** | BIOS profiles and GPU configuration | §4, §5, §8 |

---

## 4. Step 1 — Discover GPUs Without a Driver

There is no single out-of-band protocol that reports every device. Redfish coverage of GPUs varies by vendor and firmware, and Metal3 inspection (disabled in Enclave) does not list accelerators. Use three sources, cheapest first.

### 4.1 Agent Inventory (First Check)

```bash
oc get agents -n infraenv -o json \
  | jq '.items[] | {name: .metadata.name, gpus: (.status.inventory.gpus | length)}'
```

The board VGA device is counted as a GPU, so four compute GPUs appear as five entries. Write host class queries with that in mind (see [§9.1](#91-gpu-class)).

### 4.2 PCI sysfs on the Discovery OS

The Assisted discovery ISO is a live RHCOS system. NFD's PCI source reads `/sys/bus/pci/devices/<address>/` and needs no driver, no package manager and no extra tools.

| NFD behaviour | Detail |
| --- | --- |
| Mandatory attributes | `class`, `vendor`, `device`, `subsystem_vendor`, `subsystem_device` |
| Normalisation | The leading `0x` is removed and the class is cut to four hex digits. `0x030200` becomes `0302`. |
| Default whitelist | `03` (display), `0b40` (co-processors), `12` (processing accelerators) |
| NVIDIA GPU Operator | Narrows to `0300` (VGA) and `0302` (3D controller) |

Run this on the discovery OS over SSH (the `InfraEnv` injects the MSP public key). **[VERIFY]** this on the deployed release:

```bash
for d in /sys/bus/pci/devices/*; do
  c=$(cat "$d/class")
  case "$c" in
    0x03*|0x0b40*|0x12*)
      echo "$(basename "$d") class=${c:0:6} vendor=$(cat "$d/vendor") device=$(cat "$d/device")"
      ;;
  esac
done
# vendor 0x10de = NVIDIA, 0x1002 = AMD, 0x8086 = Intel
# class 0x0300 = VGA, 0x0302 = 3D controller (compute GPU)
```

### 4.3 Redfish (Cross-Check)

```bash
BMC=10.20.0.57
SYS=/redfish/v1/Systems/System.Embedded.1
curl -sk -u "$BMC_USER:$BMC_PASS" "https://$BMC$SYS/Processors?\$expand=*(\$levels=1)" \
  | jq '[.Members[] | select(.ProcessorType == "GPU")] | length'
```

Also read `/redfish/v1/Chassis/{id}/PCIeDevices`. Paths vary by vendor **[VERIFY]**.

### 4.4 What Needs a Driver

| Question | Needs a driver? | Method |
| --- | --- | --- |
| Is a GPU present, how many, which vendor and model? | **No** | Agent `.gpus`, or PCI sysfs |
| Is it healthy, how much memory, is MIG active? | **Yes** | `nvidia-smi` or the vendor tool |
| Can workloads use it? | **Yes** | GPU Operator and device plugin, or a driver in the OS image |

Store the report with the host record. If the three sources disagree, **quarantine** the host. Run driver-level tools only from a container image in the **MSP-owned Quay**, never from the public internet.

---

## 5. Step 2 — Apply a GPU BIOS Profile

> **[GAP]** ACM exposes no firmware API. This step uses route B of the main pattern (a narrow Metal3 escape hatch) as the stage 1 recommendation. The route is [open question 3](#11-open-items) and is a **[PROPOSED]** choice. **[VERIFY]** that Metal3 applies settings in `Preparing` when inspection and automated cleaning are disabled.

### 5.1 What a GPU Profile Contains

The setting names below are illustrative. Read the real names from the host's `HostFirmwareSettings.status.settings`.

| Intent | Typical setting category | Why |
| --- | --- | --- |
| Virtualization | CPU virtualization, IOMMU | KVM and GPU passthrough |
| SR-IOV | SR-IOV global enable | Network and GPU partitioning |
| GPU support | Memory-mapped I/O above 4 GB, PCIe ATS, above-4G decoding | Large-BAR GPUs fail to initialize without them |
| Performance | Power profile, C-states, sub-NUMA clustering | Consistent latency |
| Boot | UEFI, Secure Boot (`bootMode: UEFISecureBoot`) | Verified boot |
| Confidential computing | TDX or SEV-SNP enablement | Matches a `HardwareProfile` that declares it |

### 5.2 Validate and Apply

1. Read `status.schema` to find the `FirmwareSchema` for the host.
2. Check each setting name and value against `allowable_values`, `lower_bound`, `upper_bound` or `max_length`.
3. Reject the request if any setting fails. Never reboot a host into an invalid configuration.
4. Apply **before** binding the host to an ISO. Once the label is present ACM powers the host on.

```yaml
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
```

A host changed while `Available` returns to `Preparing` and reboots. Plan for the time.

### 5.3 Pin Firmware Versions (Optional)

```yaml
apiVersion: metal3.io/v1alpha1
kind: HostFirmwareComponents
metadata:
  name: nodegpu01
  namespace: infraenv
spec:
  updates:
    - component: bios
      url: https://artifacts.mgmt.example/firmware/r760-bios-2.3.5.bin
    - component: bmc
      url: https://artifacts.mgmt.example/firmware/idrac9-7.10.50.bin
```

Host firmware images from a **local, signed mirror**. A BMC must never fetch from the internet.

### 5.4 Reset on Removal

Write the class **baseline profile**, confirm `status.settings` matches, then return the host. See the main pattern, [§5.4](bmaas_golden_pattern.md#54-reset-on-removal).

---

## 6. Step 3 — Define the Storage Layer

Disk roles (boot, data, storage node) are decided late, and RAID and cleaning are destructive. Decide them in the Add flow.

### 6.1 Settings

| Concern | Setting | Applied through | Applies when |
| --- | --- | --- | --- |
| Boot disk | `spec.rootDeviceHints` (`serialNumber`, `wwn`, `minSizeGigabytes`, `rotational`). In CaaS the root disk comes from `cloud_infra.yaml`. | BMH **[GAP]** | Image on disk or custom deploy. **Not used by a live ISO.** |
| Hardware RAID | `spec.raid.hardwareRAIDVolumes` | BMH **[GAP]** | Controller supports it. iLO 5 does not. |
| Software RAID | `spec.raid.softwareRAIDVolumes` | BMH **[GAP]** | No hardware RAID |
| Data disks | Left raw, or formatted at first boot through Ignition in the `InfraEnv` | ACM | OS ISO |
| Cluster storage | Disks claimed by the storage operator (for example ODF) | Operator | OpenShift node |
| Cleaning | `spec.automatedCleaningMode` | BMH **[GAP]** | Remove flow |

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

### 6.2 Guidance

* Use **stable identifiers** (serial number or WWN) in `rootDeviceHints`. `/dev/sda` can change between boots.
* Keep **boot disks and data disks separate** in the class definition.
* RAID changes are applied in `Preparing`. Do not change them after provisioning without a rebuild.
* Mark a storage-heavy class (many NVMe drives) in its `AgentClassification` so a storage machine can be requested on its own.

### 6.3 Cleaning on Removal

Enclave creates hosts with `automatedCleaningMode: disabled`, so set `metadata` at minimum **[GAP]**. Metadata mode removes partition metadata and **does not securely erase blocks**. Where the tenant has a sanitization requirement, add a secure or cryptographic erase (for example a self-encrypting drive key reset) and record the evidence. This is an open decision.

---

## 7. Step 4 — Define the Network

| Concern | Setting | Applied through |
| --- | --- | --- |
| Provisioning NIC | `spec.bootMACAddress` | BMH |
| Provisioning network addressing | `spec.preprovisioningNetworkDataName` | BMH |
| Tenant network (bonds, VLANs, static addresses) | `NMStateConfig`, selected by the `InfraEnv` label selector. The tenant picks a published **network profile**, never a CIDR ([pattern §7.5](bmaas_golden_pattern.md#75-tenant-networks)) | ACM |
| IP allocation | Reserved CIDRs and an allocation pool | Platform network configuration |
| BMC network | Dedicated, isolated management network | Infrastructure |

Rules:

* Allocate tenant addresses from a pool that **excludes the Sovereign Core Reserved IP CIDRs**. CaaS reports an error when a new range overlaps a deployed one. Apply the same check when validating the request.
* Keep the **BMC network separate** from tenant networks. Only the metal operator and the BMaaS service reach it.
* For virtual media, the BMC must reach the image server and the Ironic HTTP endpoint (add the address to the Ironic proxy certificate SANs).
* Tenant, BMC and provisioning networks must stay separate across the whole life of the host.

```yaml
apiVersion: agent-install.openshift.io/v1beta1
kind: NMStateConfig
metadata:
  name: node04-tenant
  namespace: infraenv
  labels:
    infraenvs.agent-install.openshift.io: bmaas-<serviceInstanceId>
spec:
  interfaces:
    - name: eth0
      macAddress: aa:bb:cc:dd:ee:04
  config:
    interfaces:
      - name: eth0
        type: ethernet
        state: up
        ipv4:
          enabled: true
          address:
            - ip: 10.30.0.14
              prefix-length: 24
```

---

## 8. Step 5 — Drivers, Partitioning and Scheduling

What the service can do about a GPU depends on the OS outcome. State it in the plan description.

| OS outcome | Driver | Partitioning and scheduling | Tenant responsibility |
| --- | --- | --- | --- |
| **No OS** | None. The service cannot install drivers. | None | Driver and everything above firmware |
| **OS ISO (RHCOS live)** | None. RHCOS is meant to run the NVIDIA GPU Operator as an OpenShift node, not host-installed drivers. | None | The tenant brings its own method |
| **OS image on disk** (future) | Driver in the image | MIG or SR-IOV virtual functions, VFIO for passthrough | Workload configuration |
| **OpenShift node** | GPU Operator | Device plugin and node labels | Out of scope for tenant clusters today |

**GPU hosts are currently out of scope for tenant clusters.** CaaS does not expose GPU resources to tenants, and GPU hosts must have both plane enablement toggles OFF. The inference runbook is the exception: a platform-owned compact cluster with at least one NVIDIA GPU bare metal node and the NVIDIA GPU Operator. Where CaaS later supports tenant GPUs, use the device plugin pattern from the catalog `HardwareProfile` (`k8sIntegration.devicePluginOci`).

A general-purpose GPU server waits for the future OS image on disk option.

---

## 9. Final Configuration Reference

The `bmaas-gpu-os` plan: a `gpu-4x` host, a GPU BIOS profile, a boot-mirror RAID and an RHCOS ISO. The firmware and RAID entries are **[GAP]** items (Metal3 layer, route B). Replace placeholders with site values.

### 9.1 GPU Class

```yaml
apiVersion: agent-install.openshift.io/v1beta1
kind: AgentClassification
metadata:
  name: gpu-4x
  namespace: infraenv
spec:
  labelKey: node-class
  labelValue: gpu-4x
  query: .cpu.count >= 32 and (.gpus | length) >= 5     # [ASSUMPTION] confirm VGA count on your hardware
```

### 9.2 Host, Firmware and ISO

```yaml
# 1. [GAP] Firmware profile, applied while the host is in Preparing
apiVersion: metal3.io/v1alpha1
kind: HostFirmwareSettings
metadata:
  name: nodegpu01
  namespace: infraenv
spec:
  settings:
    ProcVirtualization: Enabled         # illustrative
    SriovGlobalEnable: Enabled
    MmioAbove4Gb: Enabled
    SysProfile: PerfOptimized
---
# 2. The tenant ISO (ACM)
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
# 3. The host. The label binds it to the ISO.
apiVersion: metal3.io/v1alpha1
kind: BareMetalHost
metadata:
  name: nodegpu01
  namespace: infraenv
  labels:
    infraenvs.agent-install.openshift.io: bmaas-<serviceInstanceId>
    bmaas.sovereign-core.ibm.com/service-instance-id: "<serviceInstanceId>"   # [PROPOSED]
    bmaas.sovereign-core.ibm.com/flow-id: "<flowId>"                           # [PROPOSED]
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

Dell iDRAC hosts use `idrac-virtualmedia`, not `redfish-virtualmedia`. **[VERIFY]** that the ACM abstraction accepts the iDRAC scheme. Because the ISO is a live image, `rootDeviceHints` and RAID prepare the disks for the tenant and are not used to install the OS.

Request fragment:

```yaml
spec:
  hostClass: gpu-4x
  biosProfile: gpu-inference
  os:
    mode: iso
    iso: rhcos
  storage:
    raid: boot-mirror
```

---

## 10. Checklist Summary

### Evaluation Phase

* Inventory GPU models, driver support and Redfish coverage per vendor in the pool.
* Confirm how many entries the agent reports per GPU server (the VGA device).
* Identify storage-heavy machines and their disk roles.

### Design Phase

* Write a GPU BIOS profile per vendor and model, and a baseline for reset.
* Decide RAID layout and `rootDeviceHints` for each class.
* Decide the data sanitization level on removal.
* Allocate tenant address pools outside the Reserved IP CIDRs and isolate the BMC network.
* Write the plan text for what the tenant must provide (drivers, partitioning).

### Implementation Phase

* Implement the three-source GPU check and quarantine on disagreement.
* Implement `FirmwareSchema` validation before any firmware write.
* Apply firmware and RAID before binding the host to an ISO.
* Apply `NMStateConfig` and check CIDR overlap at validation time.

### Validation Phase

* Confirm a GPU host reports the expected count from the agent, PCI sysfs and, where supported, Redfish.
* Confirm BIOS settings match the profile after provisioning and the baseline after removal.
* Confirm RAID volumes are visible and disks are cleaned on removal.
* Confirm tenant, BMC and provisioning networks stay separate.
* Simulate a GPU count mismatch and confirm quarantine.

---

## 11. Open Items

| # | Question | Where it matters |
| --- | --- | --- |
| 3 | BIOS, RAID and cleaning: route A, B or C? | §5, §6 |
| 7 | What are the real hardware classes (GPU models, disk layouts) for the host table? | §9 |
| extra | Does the sysfs read agree with the agent `.gpus` list on the target hardware? | §4 |
| extra | Which driver and container image does the service use for health checks (`nvidia-smi`), and from which MSP-owned registry? | §4 |

The numbered items match the [main pattern](bmaas_golden_pattern.md#11-open-items). The "extra" items are specific to this variant.

---

## 12. References

* [Node Feature Discovery](https://github.com/kubernetes-sigs/node-feature-discovery)
* [Node Feature Discovery: PCI source](https://github.com/kubernetes-sigs/node-feature-discovery/blob/master/source/pci/utils.go)
* [Node Feature Discovery: worker configuration reference](https://kubernetes-sigs.github.io/node-feature-discovery/stable/reference/worker-configuration-reference.html)
* [Metal3 BareMetalHost API](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [Metal3 supported hardware](https://book.metal3.io/bmo/supported_hardware.html)
* [OpenShift bare metal configuration (HostFirmwareSettings, FirmwareSchema)](https://docs.redhat.com/en/documentation/openshift_container_platform/4.11/html/post-installation_configuration/post-install-bare-metal-configuration)
* [DMTF Redfish specification](https://www.dmtf.org/standards/redfish)
* [Red Hat Sovereign Enclave, `stable` branch](https://github.com/rh-ecosystem-edge/enclave/tree/stable)
* [Sovereign Core: Configuring AgentClassification resources (1.0.0)](https://www.ibm.com/docs/en/sovereign-core/1.0.0?topic=service-configuring-agentclassification-resources)
* [Bare Metal as a Service golden pattern (main)](bmaas_golden_pattern.md)
* [IAM Integration Golden Pattern: Grafana case study](https://github.com/IBM/sovereign-core-catalog/blob/main/docs/golden-pattern/grafana/grafana_case.md)
