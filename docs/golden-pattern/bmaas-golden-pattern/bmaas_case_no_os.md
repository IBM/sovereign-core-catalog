# Bare Metal as a Service Golden Pattern for Sovereign Core

## Case Study: No OS — Reserve a Bare Machine and Hand Over Management

> **Audience:** Sovereign Core platform engineers who implement the **no OS** outcome of Bare Metal as a Service (BMaaS).  
> **Goal:** Provide a practical, step-by-step guide on how to reserve a physical server without mounting any ISO, decide who holds BMC access, and tear the reservation down so nothing leaks to the next tenant.

`Companion cases: this is a variant of the main pattern. Host classes, Redfish verification, host selection, the request resource, IAM roles, the wizard and the shared lifecycle are in bmaas_golden_pattern.md and are not repeated here. Related variants: OS ISO (bmaas_case_os_iso.md) and GPU and storage layers (bmaas_case_gpu_storage.md).`

> **Status: DRAFT for review.** BMaaS is a core Sovereign Core service. Items that still need confirmation are marked **[PROPOSED]**, **[ASSUMPTION]** or **[VERIFY]**. Open questions are listed in [§11](#11-open-items).

---

## Table of Contents

1. [Overview](#1-overview)
2. [Platform Capabilities](#2-platform-capabilities)
3. [What We Are Building](#3-what-we-are-building)
4. [Step 1 — Reserve the Host](#4-step-1--reserve-the-host)
5. [Step 2 — Choose the BMC Access Model](#5-step-2--choose-the-bmc-access-model)
6. [Step 3 — Provide Service Actions](#6-step-3--provide-service-actions)
7. [Step 4 — Hand Over and Query](#7-step-4--hand-over-and-query)
8. [Step 5 — Remove Without Leaks](#8-step-5--remove-without-leaks)
9. [Final Configuration Reference](#9-final-configuration-reference)
10. [Checklist Summary](#10-checklist-summary)
11. [Open Items](#11-open-items)
12. [References](#12-references)

---

## 1. Overview

"No OS" is not "no service". The tenant receives a **reserved, BMC-managed machine** and installs its own OS with its own tooling. The service still:

* reserves the host and keeps it out of every other pool,
* applies the BIOS decision, and the RAID and network layers if the plan includes them,
* manages power, and
* decides **who holds BMC access**.

Nothing is mounted. The `BareMetalHost` is simply **not bound to a tenant `InfraEnv`**.

---

## 2. Platform Capabilities

For more information see:

* [Metal3 BareMetalHost API](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [DMTF Redfish specification](https://www.dmtf.org/standards/redfish)

| Capability | How it appears | Gap |
| --- | --- | --- |
| Reserve a host | Labels on the `Agent` and `BareMetalHost` (`service-instance-id`, `flow-id`) | No |
| Hold the host | Labels and `consumerRef`, not Metal3 state | No |
| Power control | BMH `spec.online`. No separate ACM power API **[VERIFY]** | Partial |
| Boot device and virtual media | Redfish through the service. Not an ACM function. | Direct |
| BMC credentials | Platform secret store, read by the service identity only | No |
| BIOS, RAID, cleaning | Metal3 layer (main pattern, [§5.2](bmaas_golden_pattern.md#52-how-to-reach-the-settings)) | **[GAP]** |

> **Note:** Metal3 treats a host without an image as `Available`. A reserved, no-OS host is therefore held by **labels and `consumerRef`**, not by Metal3 state. The service must enforce that nothing else, including CaaS, selects it.

---

## 3. What We Are Building

```mermaid
flowchart TD
    A[Request: os.mode = none] --> H[Select, verify and reserve host]
    H --> Q{BIOS profile?}
    Q -- Yes --> F[GAP: apply HostFirmwareSettings]
    Q -- No --> R
    F --> R[Do not bind to a tenant InfraEnv]
    R --> M{BMC access model}
    M -- Service-mediated --> S[Tenant uses service actions]
    M -- Delegated --> D[Scoped Redfish account for the instance]
    S --> Z[Ready: tenant installs its own OS]
    D --> Z
```

| Plan | BIOS | Result |
| --- | --- | --- |
| `bmaas-raw` | No BIOS | Reserved bare machine, as delivered |
| `bmaas-tuned` | Named profile | Machine tuned for the tenant's own installer |

The tenant is responsible for the OS, the drivers and any configuration above firmware level. **State this in the plan description.** The service cannot install GPU drivers for a no-OS plan.

---

## 4. Step 1 — Reserve the Host

Follow the shared selection algorithm (main pattern, [§4.4](bmaas_golden_pattern.md#44-selection-algorithm)): select by `node-class`, verify over Redfish, then reserve with both labels in one patch using `resourceVersion`.

```bash
oc label bmh node04 -n infraenv \
  bmaas.sovereign-core.ibm.com/service-instance-id=<serviceInstanceId> \
  bmaas.sovereign-core.ibm.com/flow-id=<flowId> --overwrite
oc label agent <agent-name> -n infraenv \
  bmaas.sovereign-core.ibm.com/service-instance-id=<serviceInstanceId> --overwrite
```

The label names are **[PROPOSED]**. In production write both labels in a single patch with optimistic locking.

Two rules for this outcome:

1. **Leave the `infraenvs.agent-install.openshift.io` label as it is, or set it to the base `InfraEnv`.** Do not point it at a tenant `InfraEnv`, or ACM mounts an ISO. **[VERIFY]** what ACM does with a host that stays bound to the base discovery ISO while reserved.
2. **Keep the `node-class` label.** `AgentClassification` re-applies it if removed. CaaS must honour the BMaaS label as the exclusion marker. It skips only `requires-cleanup` and live reservations today, and its reservation expires after 10 minutes, so BMaaS needs its own durable label ([open question 5](#11-open-items)).

---

## 5. Step 2 — Choose the BMC Access Model

The service must decide who holds BMC access for the instance lifetime.

| Model | Tenant access | Risk |
| --- | --- | --- |
| **Service-mediated** (recommended) | Tenant uses service actions: power, boot device, change ISO. The platform keeps the BMC credentials. | Smaller feature set. Strongest sovereignty. |
| **Delegated BMC account** | The service creates a scoped Redfish account for the instance lifetime. | Tenant can change firmware and BMC settings unless the role is restricted. Must be removed on teardown. |
| **Out-of-band network exposure** | Tenant reaches the BMC network directly. | **Not recommended.** Breaks isolation. |

Whichever model is used, the Remove flow must **delete any delegated account and rotate the BMC password**. The access model is a request parameter (`bmcAccess`) and can change in place. Which model the platform will support is an open decision (see the "extra" item in [§11](#11-open-items)).

Store BMC credentials in the platform secret store, never in Git. Keep the BMC network separate from tenant networks.

---

## 6. Step 3 — Provide Service Actions

For the service-mediated model, the tenant needs actions because it cannot reach the BMC:

| Action | Role needed | Mechanism |
| --- | --- | --- |
| Power on, power off, reboot | `BMAAS_OPERATOR` | BMH `spec.online` or Redfish `ComputerSystem.Reset` |
| Change boot device | `BMAAS_OPERATOR` | Redfish `Boot` override |
| Attach or change an ISO | `BMAAS_OPERATOR` | From the provider-published list only (see the [OS ISO case](bmaas_case_os_iso.md#4-step-1--publish-the-iso-catalog)) |
| View status and inventory | `BMAAS_VIEWER` | Query response |

Example Redfish reset, run by the service and never from a tenant network:

```bash
curl -sk -u "$BMC_USER:$BMC_PASS" -X POST \
  -H 'Content-Type: application/json' \
  -d '{"ResetType":"GracefulRestart"}' \
  "https://$BMC/redfish/v1/Systems/System.Embedded.1/Actions/ComputerSystem.Reset"
```

Action paths and reset types vary by vendor **[VERIFY]**. Tenants never supply a URL. Every action carries the `flowId` in the service log.

---

## 7. Step 4 — Hand Over and Query

Mark the instance `Ready` only when the health gate passes:

| Check | Source | Pass |
| --- | --- | --- |
| Host reserved | `service-instance-id` label on `Agent` and BMH | Present |
| Power state | Redfish `PowerState`, `status.poweredOn` | As the plan says |
| Hardware health | Redfish `Status.Health` | `OK` |
| BIOS drift | `HostFirmwareSettings.status.settings` against the profile | None |
| No tenant ISO bound | BMH label | Not a tenant `InfraEnv` |

Create the tenant role bindings and return the access details: the service endpoint, and for the delegated model the scoped account. Start metering.

---

## 8. Step 5 — Remove Without Leaks

For no-OS the tenant owns the disk contents, so the removal flow must assume the disks are dirty.

1. **Power down** gracefully. Give the tenant the retention window if the plan defines one. Local data is lost.
2. **Revoke BMC access.** Delete any delegated Redfish account. **Rotate the BMC password** in all models.
3. **Clean disks.** Enclave sets `automatedCleaningMode: disabled`, so set `metadata` at minimum **[GAP]**. Metadata mode does not securely erase blocks. Because the tenant had full control of the disks, decide whether the plan requires a secure or cryptographic erase and record the evidence. This is an open decision.
4. **Reset firmware** to the class baseline and confirm `status.settings` matches (main pattern, [§5.4](bmaas_golden_pattern.md#54-reset-on-removal)). The tenant may have changed settings.
5. **Check for tenant OS leftovers.** Detach any virtual media and reset the boot device to the platform default.
6. **Remove access and records.** Delete role bindings, Secrets and network entries, and release the address.
7. **Orphan check.** No Secrets, labels, role bindings or addresses remain.
8. **Return the host** to the pool: boot the base discovery ISO, wait until the agent reappears with its `node-class` label, then remove the reservation labels.
9. **Close records.** Stop metering and issue the removal evidence.

---

## 9. Final Configuration Reference

The `bmaas-raw` plan: no BIOS, no OS. The host is registered and reserved, but carries no tenant `InfraEnv` label.

```yaml
apiVersion: metal3.io/v1alpha1
kind: BareMetalHost
metadata:
  name: node04
  namespace: infraenv
  labels:
    bmaas.sovereign-core.ibm.com/service-instance-id: "<serviceInstanceId>"   # [PROPOSED]
    bmaas.sovereign-core.ibm.com/flow-id: "<flowId>"                           # [PROPOSED]
spec:
  online: true
  architecture: x86_64
  bootMode: UEFI
  bootMACAddress: "aa:bb:cc:dd:ee:04"
  bmc:
    address: redfish-virtualmedia+https://10.20.0.57/redfish/v1/Systems/1
    credentialsName: node04-bmc-secret
  automatedCleaningMode: metadata       # [GAP] Enclave default is disabled
  # no image, no customDeploy: the machine is reserved and powered, the tenant installs its own OS
```

Request fragment:

```yaml
spec:
  hostClass: compute-std
  biosProfile: none
  os:
    mode: none
  bmcAccess: service-mediated
```

---

## 10. Checklist Summary

### Evaluation Phase

* Decide which BMC access model the platform supports.
* Decide whether tenants may attach an ISO themselves, and from which list.
* Decide the data sanitization level on removal.

### Design Phase

* Define `BMAAS_OPERATOR` actions and the Redfish calls behind each one.
* Write a baseline BIOS profile per class for reset.
* Write the plan text: the tenant owns the OS, drivers and configuration above firmware.

### Implementation Phase

* Reserve hosts with both labels in a single patch.
* Implement the service actions and log the `flowId` on each.
* Implement BMC password rotation and delegated-account deletion.

### Validation Phase

* Confirm CaaS does not select a reserved no-OS host.
* Confirm a tenant cannot reach the BMC network in the service-mediated model.
* Remove an instance and confirm the BMC password changed, firmware matches the baseline, disks were cleaned, and the host was rediscovered.
* Simulate a BMC failure mid-provision and confirm rollback and quarantine.

---

## 11. Open Items

| # | Question | Where it matters |
| --- | --- | --- |
| 3 | BIOS, RAID and cleaning: route A, B or C? | §2, §8 |
| 5 | Which label does CaaS honour as the exclusion marker? | §4 |
| extra | Which BMC access model will the platform support? | §5 |

The numbered items match the [main pattern](bmaas_golden_pattern.md#11-open-items). The "extra" item is specific to this variant and is not part of the shared list of seven.

---

## 12. References

* [Metal3 BareMetalHost API](https://github.com/metal3-io/baremetal-operator/blob/main/docs/api.md)
* [DMTF Redfish specification](https://www.dmtf.org/standards/redfish)
* [Red Hat Sovereign Enclave, `stable` branch](https://github.com/rh-ecosystem-edge/enclave/tree/stable)
* [Bare Metal as a Service golden pattern (main)](bmaas_golden_pattern.md)
* [IAM Integration Golden Pattern: Grafana case study](https://github.com/IBM/sovereign-core-catalog/blob/main/docs/golden-pattern/grafana/grafana_case.md)
