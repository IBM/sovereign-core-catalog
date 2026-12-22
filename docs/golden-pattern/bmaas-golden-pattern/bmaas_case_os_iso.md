# Bare Metal as a Service Golden Pattern for Sovereign Core

## Case Study: OS ISO — Boot a Tenant Machine from an ISO Through ACM

> **Audience:** Sovereign Core platform engineers who implement the **OS ISO** outcome of Bare Metal as a Service (BMaaS).  
> **Goal:** Provide a practical, step-by-step guide on how to publish an OS ISO, bind a reserved host to it through the ACM layer, hand the machine to the tenant, and return it to the pool. **Today the only ISO is CoreOS (RHCOS).**

`Companion cases: this is a variant of the main pattern. Host classes, Redfish verification, host selection, the request resource, IAM roles, the wizard and the shared lifecycle are in bmaas_golden_pattern.md and are not repeated here. Related variants: no OS (bmaas_case_no_os.md) and GPU and storage layers (bmaas_case_gpu_storage.md).`

> **Status: DRAFT for review.** BMaaS is a core Sovereign Core service. Items that still need confirmation are marked **[PROPOSED]**, **[ASSUMPTION]** or **[VERIFY]**. Open questions are listed in [§11](#11-open-items).

---

## Table of Contents

1. [Overview](#1-overview)
2. [Platform Capabilities](#2-platform-capabilities)
3. [What We Are Building](#3-what-we-are-building)
4. [Step 1 — Publish the ISO Catalog](#4-step-1--publish-the-iso-catalog)
5. [Step 2 — Create the Tenant InfraEnv](#5-step-2--create-the-tenant-infraenv)
6. [Step 3 — Bind the Host to the ISO](#6-step-3--bind-the-host-to-the-iso)
7. [Step 4 — Verify and Hand Over](#7-step-4--verify-and-hand-over)
8. [Step 5 — Remove and Return the Host](#8-step-5--remove-and-return-the-host)
9. [Final Configuration Reference](#9-final-configuration-reference)
10. [Checklist Summary](#10-checklist-summary)
11. [Open Items](#11-open-items)
12. [References](#12-references)

---

## 1. Overview

The OS ISO outcome is the default BMaaS path. It is the same mechanism CaaS uses for the OpenShift ISO: **ACM generates an ISO, and the metal operator mounts it over Redfish virtual media.** The difference is that the tenant chooses the ISO from a list the MSP published.

The tenant receives a machine booted from the ISO. The service never writes to the Metal3 API for this outcome. It writes ACM objects only: an `InfraEnv`, an optional `NMStateConfig` and one label on the `BareMetalHost`.

> **Available today:** CoreOS (RHCOS) only. RHEL, other Linux and Windows are future work.

---

## 2. Platform Capabilities

For more information see:

* [Metal3: Booting from Live ISO](https://book.metal3.io/bmo/live-iso)
* [Assisted Installer: BMH agent controller](https://github.com/openshift/assisted-service/blob/master/internal/controller/controllers/bmh_agent_controller.go)
* [Red Hat Sovereign Enclave (`stable` branch)](https://github.com/rh-ecosystem-edge/enclave/tree/stable)

### 2.1 What `live-iso` Means

`live-iso` is a value of `BareMetalHost.spec.image.format`. It tells Metal3 and Ironic **not to write an image to disk**. The ISO is attached as virtual media and the machine boots from it.

| Property | What it means for this outcome |
| --- | --- |
| **Boot, not deploy** | Nothing is written to disk. The machine runs from memory. A reboot discards its state. |
| **Virtual media only** | Designed for Redfish virtual media, which is what Sovereign Core uses. |
| **No checksum** | `checksum` is ignored. Protect the ISO another way (see [§4.2](#42-protect-the-iso)). |
| **No `rootDeviceHints`, no `userData`** | First-boot configuration must be **inside the ISO**. The `InfraEnv` provides it through the SSH key and the ignition override. |
| **Who sets it** | The Assisted BMH controller. It copies the `InfraEnv` ISO URL into `spec.image.url`, sets `format: live-iso` and `online: true`. Enclave does not set it directly. |

`live-iso` is already in use on the Landing Zone for every discovery ISO.

### 2.2 What ACM Serves

The ISO that ACM serves for an `InfraEnv` is **RHCOS plus the Assisted agent ignition**. A tenant machine booted from it registers with ACM as an agent. A plain RHCOS ISO without the agent can be mounted in theory (platform team, 2026-12-09), but only through the Metal3 layer with `format: live-iso` and a URL on the Landing Zone web server. That is a **[GAP]** item, and ACM would not manage the host.

### 2.3 Capabilities Used

| Capability | Object | Gap |
| --- | --- | --- |
| ISO catalog | `AgentServiceConfig.spec.osImages`, `ClusterImageSet` | No |
| ISO generation | `InfraEnv` (`imageType`, `sshAuthorizedKey`, `agentLabels`) | No |
| Binding | BMH label `infraenvs.agent-install.openshift.io` | No |
| Host network | `NMStateConfig` | No |
| Agent status | `Agent` conditions | No |
| Install RHCOS to disk | None outside a cluster build | **[VERIFY]** |

---

## 3. What We Are Building

A tenant selects **OS ISO** in the wizard and picks an ISO from the provider's list. The service creates a per-instance `InfraEnv`, binds the reserved host to it, and returns the access endpoint.

```mermaid
flowchart LR
    T[Tenant] --> S[BMaaS service]
    S -->|1. create| IE[InfraEnv: tenant ISO]
    S -->|2. label BMH| BMH[BareMetalHost in infraenv]
    IE -->|ISO URL| ABC[Assisted BMH controller]
    BMH --> ABC
    ABC -->|spec.image, live-iso, online| MO[Metal operator and Ironic]
    MO -->|Redfish virtual media| BMC[Server BMC]
    BMC --> A[Agent registers in ACM]
    A -->|status| S
```

| Component | Role |
| --- | --- |
| **BMaaS service** **[PROPOSED]** | Creates the `InfraEnv`, labels the host, observes the `Agent`. |
| **ACM and Assisted Installer** | Generates the ISO. Its BMH controller sets the image on the host. |
| **Landing Zone HTTP server** | Serves the ISO to the BMC virtual media client. |
| **Metal operator and Ironic** | Mount the ISO and power the host on. |

### Key identifiers

> * **`serviceInstanceId`**: names the tenant `InfraEnv` (`bmaas-<serviceInstanceId>`) **[PROPOSED]**.
> * **`flowId`**: carried to every agent that boots the ISO through `InfraEnv.spec.agentLabels`.

---

## 4. Step 1 — Publish the ISO Catalog

**The ISO list is an MSP-controlled catalog.** The tenant selects from a short list and never supplies a URL.

### 4.1 The List

| ISO | Status | Notes |
| --- | --- | --- |
| **CoreOS (RHCOS)** | **Available today** | The ISO Sovereign Core uses for installation and agent discovery. |
| RHEL | Future | Needs an installable image and first-boot configuration. **[VERIFY]** |
| Other Linux | Future | Same requirements as RHEL. |
| Windows | Out of scope | Needs an image that accepts first-boot configuration. **[VERIFY]** |

In CaaS the list is `AgentServiceConfig.spec.osImages`, kept in step with `ClusterImageSet`. Each Enclave entry has `cpuArchitecture`, `openshiftVersion`, `url` and `version` and points at an RHCOS live ISO on the Landing Zone web server. Follow the same rule so one source of truth drives both services. The list is keyed by **OpenShift version**, so a non-OpenShift ISO has no obvious place ([open question 6](#11-open-items)).

### 4.2 Protect the ISO

* Host ISOs on the **Landing Zone HTTP server**, reachable from the BMC and the provisioning network.
* Serve over HTTPS and restrict write access to the web server directory. Metal3 does not verify the ISO.
* Verify and sign the source ISO when the MSP downloads it.
* The **MSP owns** the ISOs, repositories and licences. A Red Hat image needs a valid subscription held by the MSP. Tenants never supply a key.
* Mirror everything locally. A machine must never fetch packages from the public internet.

### 4.3 What the Tenant Gets with RHCOS

State this plainly in the plan description:

* RHCOS is an image-based OS configured at first boot with Ignition. It is built to be an OpenShift node, not a general-purpose server, and has no package manager for ad hoc installs.
* The ISO is a **live system**. It runs from memory and does not install RHCOS to disk, so tenant state does not survive a reboot.
* The tenant reaches the machine by console, or by SSH where an SSH key was injected.
* A general-purpose Linux server needs the future **OS image on disk** option.

---

## 5. Step 2 — Create the Tenant InfraEnv

Create one `InfraEnv` per tenant instance. **[PROPOSED]** ([open question 4](#11-open-items)).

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

Wait until the `InfraEnv` reports an ISO download URL:

```bash
oc get infraenv bmaas-<serviceInstanceId> -n infraenv \
  -o jsonpath='{.status.isoDownloadURL}'
```

If the tenant network needs static addressing, create an `NMStateConfig` with the same selector label. Network rules are in the [GPU and storage case](bmaas_case_gpu_storage.md#7-step-4--define-the-network).

---

## 6. Step 3 — Bind the Host to the ISO

Before binding, the host must already be selected, verified and reserved, and its BIOS decision applied (main pattern, Steps 1 and 2). Once the label is set, ACM sets the image and powers the host on.

```bash
# Bind the host to the tenant InfraEnv. ACM sets the ISO and powers the host on.
oc label bmh node04 -n infraenv \
  infraenvs.agent-install.openshift.io=bmaas-<serviceInstanceId> --overwrite
```

Watch the host:

```bash
oc get bmh node04 -n infraenv \
  -o jsonpath='{.status.provisioning.state}{"\n"}'
oc get agents -n infraenv --show-labels
```

**[VERIFY]** that the `BareMetalHost`, `NMStateConfig` and `InfraEnv` must share a namespace, that more than one `InfraEnv` may exist in `infraenv`, and that ACM re-links a host when its label changes ([open question 4](#11-open-items)).

If the BMC is a Dell iDRAC, the address scheme is `idrac-virtualmedia+https://` and not `redfish-virtualmedia+https://`. **[VERIFY]** that the ACM abstraction accepts it.

---

## 7. Step 4 — Verify and Hand Over

Provisioned is not the same as working. The BMH state alone is not enough for an ISO, because the `Agent` shows whether the booted ISO reached ACM.

| Check | Source | Pass |
| --- | --- | --- |
| Host state | BMH `status.provisioning.state` | `Provisioned` |
| Operational status | BMH `status.operationalStatus` | `OK` |
| Booted ISO reached ACM | `Agent` conditions (for example `Connected`, `Validated`) **[VERIFY]** names | Present and true |
| Hardware health | Redfish `Status.Health` | `OK` |

When all pass:

1. Mark the instance `Ready` and create the tenant role bindings (main pattern, [§7.3](bmaas_golden_pattern.md#73-iam-roles)).
2. Return the endpoint (console, and SSH where applicable) in the Query response.
3. Start metering.

---

## 8. Step 5 — Remove and Return the Host

A host that ran an OS ISO is no longer a discovered agent. It must be rediscovered before it re-enters the pool.

1. **Power down** gracefully.
2. **Unbind.** Relabel the `BareMetalHost` back to the base `InfraEnv`, then delete the tenant `InfraEnv`.

   ```bash
   oc label bmh node04 -n infraenv \
     infraenvs.agent-install.openshift.io=infraenv --overwrite
   oc delete infraenv bmaas-<serviceInstanceId> -n infraenv
   ```

   **[VERIFY]** that ACM clears the image and reboots into the base discovery ISO.
3. **Clean disks and reset firmware** as the plan requires (main pattern, [§8.3](bmaas_golden_pattern.md#83-remove)). The live ISO wrote nothing to disk, but earlier steps may have.
4. **Revoke access.** Remove the SSH key with the deleted `InfraEnv`, delete role bindings, delete `NMStateConfig` and Secrets.
5. **Wait for rediscovery.** The agent must reappear with its `node-class` label. Then remove the reservation labels.
6. **Check for the known defect.** A `BareMetalHost` in `infraenv` with `spec.online: false` while `oc get agents -n infraenv` returns nothing means agents were not released. Follow the Day 2 agent procedure before returning the host.
7. **Close records.** Stop metering and issue the removal evidence.

---

## 9. Final Configuration Reference

The `bmaas-os` plan: a named BIOS profile, an RHCOS ISO. Replace placeholders with site values.

```yaml
# 1. Tenant ISO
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
# 2. The host. The label is the binding to the ISO.
apiVersion: metal3.io/v1alpha1
kind: BareMetalHost
metadata:
  name: node04
  namespace: infraenv
  labels:
    infraenvs.agent-install.openshift.io: bmaas-<serviceInstanceId>
    bmaas.sovereign-core.ibm.com/service-instance-id: "<serviceInstanceId>"   # [PROPOSED]
    bmaas.sovereign-core.ibm.com/flow-id: "<flowId>"                           # [PROPOSED]
  annotations:
    inspect.metal3.io: disabled
spec:
  bootMACAddress: "aa:bb:cc:dd:ee:04"
  bmc:
    address: redfish-virtualmedia+https://10.20.0.57/redfish/v1/Systems/1
    credentialsName: node04-bmc-secret
  # no spec.image: ACM sets it from the InfraEnv (format live-iso)
```

Request fragment:

```yaml
spec:
  os:
    mode: iso
    iso: rhcos          # only value today
```

---

## 10. Checklist Summary

### Evaluation Phase

* Confirm that the only ISO today is CoreOS (RHCOS) and agree the plan wording with the MSP.
* Confirm the BMC scheme for each vendor (virtual media, and the iDRAC variant).
* Decide who owns the ISOs, repositories and licences. In Sovereign Core this is the MSP.

### Design Phase

* Decide how the ISO list is kept in step with `osImages` and `ClusterImageSet`.
* Decide the SSH and console access model for the tenant.
* Decide how a non-OpenShift ISO is added ([open question 6](#11-open-items)).

### Implementation Phase

* Serve ISOs from the Landing Zone over HTTPS with restricted write access.
* Create the per-instance `InfraEnv` and wait for the ISO URL.
* Label the host and watch the BMH and `Agent` states.
* Implement the unbind, rediscovery and orphan check on removal.

### Validation Phase

* Boot a host from the RHCOS ISO and confirm the agent registers.
* Confirm the SSH key and `InfraEnv` are gone after removal.
* Confirm the host is rediscovered with its `node-class` label.
* Confirm a second request during binding does not reserve the same host.
* Confirm no tenant state survives a reboot, and that the plan text says so.

---

## 11. Open Items

| # | Question | Where it matters |
| --- | --- | --- |
| 2 | Does Sovereign Core install or extend Enclave, and which release? | §4, §6 |
| 4 | Is one `InfraEnv` per tenant supported in `infraenv`, and does ACM re-link a host when its label changes? | §5, §6, §8 |
| 6 | How does an MSP add a non-OpenShift ISO? `osImages` is keyed by OpenShift version. | §4 |

The numbers match the open-items table in the [main pattern](bmaas_golden_pattern.md#11-open-items).

---

## 12. References

* [Metal3: Booting from Live ISO](https://book.metal3.io/bmo/live-iso)
* [Metal3 design: boot-iso API for BareMetalHost](https://github.com/metal3-io/metal3-docs/blob/main/design/baremetal-operator/bmh_live_iso.md)
* [Assisted Installer: BMH agent controller](https://github.com/openshift/assisted-service/blob/master/internal/controller/controllers/bmh_agent_controller.go)
* [Red Hat Sovereign Enclave, `stable` branch](https://github.com/rh-ecosystem-edge/enclave/tree/stable)
* [Managing bare metal hosts with Red Hat ACM](https://docs.redhat.com/en/documentation/red_hat_advanced_cluster_management_for_kubernetes/2.15/html/clusters/cluster_mce_overview#cim-intro)
* [Sovereign Core: Managing bare metal servers as ACM agents, Day 2 (1.2.0)](https://www.ibm.com/docs/en/SSCYBM3_1.2.0/Installation/baremetal-agents-day2.html)
* [Bare Metal as a Service golden pattern (main)](bmaas_golden_pattern.md)
* [IAM Integration Golden Pattern: Grafana case study](https://github.com/IBM/sovereign-core-catalog/blob/main/docs/golden-pattern/grafana/grafana_case.md)
