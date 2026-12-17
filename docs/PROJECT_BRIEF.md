# OLVM Deployment Companion — project brief

The Companion takes a customer or partner administrator from a blank deployment plan to a working Oracle Linux Virtualization Manager (OLVM) proof of concept. An attached SC coaches the administrator through choices and troubleshooting. The notebook supplies the commands, Manager clicks, expected observations and capture fields that both people can work from. [Open the notebook](../README.md#quick-start--open-the-notebook-in-vs-code) · [Illustrated team guide (PDF)](../output/pdf/OLVM_PoC_Assistant_Team_Guide.pdf)

## Purpose and success

An administrator who has completed introductory OLVM training should be able to repeat the installation on their own infrastructure, explain what each step changes and show how they verified it. The project draws on Oracle's *Deploy Oracle Virtualization – from Setup to Administration* lab and the qualified native installation and administration procedures. The proof of concept ends with a tested guest, a recorded migration and a host returned to service. The separate customer handoff is described below. [Source material](SOURCES.md)

## Audience and SC involvement

The administrator brings VMware experience and may be new to Oracle Linux, OLVM or Jupyter. The **administrator** opens the notebook, operates the named target or Manager portal and records actual results. The **SC** helps qualify the site's choices, interpret a discrepancy and decide when to stop or resume. A successful shell exit or green host row answers only the check it actually measures. This distinction matters when a VM has moved successfully but a guest service missed a response.

## Presentation and customer access

The current delivery uses the customer's local VS Code, Microsoft's Python and Jupyter extensions, and a project Python environment. A short installation guide gets the administrator to the first interactive control. The notebook itself requires neither an AI service nor a custom extension. Hosting the notebook for browser access after LiveLab training is a proposed delivery option. In either model the customer performs deployment actions in the customer environment. Windows-specific onboarding is outside the current focus. [Install and open](GETTING_STARTED_JUPYTER.md)

## Interactive opening experience

The opening explains OLVM, the work ahead and the success criteria. The administrator selects the deployment in **Checkpoint A → 1 · Plan** before the notebook shows its architecture. Each path has a blank plan and a manual sample build sheet. The topology diagram illustrates roles. The plan and observed inventory determine the actual hosts, storage, networks and VM placement.

| Walkthrough | Manager and enrollment | End of the guided exercise |
| --- | --- | --- |
| **Three-node standalone Manager** (preferred) | One dedicated Manager plus two physical KVM hosts. Set up the Manager and enroll each host in the intended cluster. | The Oracle Linux test VM moves from host01 to host02. Host01 enters Maintenance and returns Up. The guest stays healthy on host02. |
| **Two-node self-hosted engine (SHE)** | Host01 bootstraps the single Manager VM. Host02 joins using **Hosted Engine → Deploy**. Keep Engine storage separate from VM data. | The test VM moves from host02 to host01, alongside the Manager. Host02 enters Maintenance and returns Up. Both HA clients and the Manager portal contribute independent evidence. |

## Guided administrator workflow

The seven tabs follow one record through the exercise. Each target command or portal action identifies its purpose, execution location, prerequisites, expected result and where the result goes. Retain partial outcomes, issue details, corrections and the fresh check that justified continuing. Reference sensitive logs in approved private storage.

| Notebook tab | What the administrator does and retains |
| --- | --- |
| Checkpoint A | Enter intent. Verify named nodes, addresses, DNS, time, content sources and storage visibility. Record the collection time, source and interpretation for each required check. [Readiness checklist](READINESS_CHECKLIST.md) |
| Checkpoint B | Prepare each role against its qualified OS, kernel and repository profile. Keep original install receipts and collect effective boot and storage facts after changes. [Native preparation](NATIVE_PREPARATION.md) |
| Deploy and verify | Review the intended deployment, perform the selected setup, verify the Manager and enroll each host. Record separate Up observations with the intended host and cluster identity. [Native deployment](NATIVE_DEPLOYMENT.md) |
| Storage and networks | Create one shared NFS VM-data domain. Verify both managed connections. Create the VM network and vNIC profile and check each host mapping. On SHE protect the distinct Engine domain and recheck HA. [Storage and networks](NATIVE_STORAGE_NETWORKING.md) |
| Template and test VM | Verify the staged Oracle Linux OVA against its published SHA-256, import the registered template, then create and boot a distinct VM. Test its filesystem, DNS and agreed endpoint. [Template and guest](NATIVE_TEMPLATE_VM.md) |
| Live migration | Record source, peer, guest boot and monitoring. Review one move in Manager. Verify actual placement and fresh guest results and retain the original continuity samples, including failures or gaps. [Live migration](NATIVE_LIVE_MIGRATION.md) |
| Host maintenance | Qualify inventory and peer capacity, review entry, observe Maintenance, then review Activate and verify Up. Recheck the guest and Manager independently and retain monitoring through return. [Host maintenance](NATIVE_HOST_MAINTENANCE.md) |

For example, SHE check HM04 tells the administrator to run the HA query separately on each KVM host. The reporter's name and timestamp stay with its own host fields. The healthy Engine owner and the Manager and Engine-domain IDs come from the indicated status and portal views. This lets the SC spot two reports attributed to the same host before accepting the result.

![HM04 notebook excerpt with the separate host01 and host02 checks and the commands to collect HA evidence](images/she-host-health.png)

## Approved PoC success criteria

| Outcome | Evidence at the customer site |
| --- | --- |
| Manager and two hosts | Trusted Manager access and both intended KVM hosts operational in the intended cluster. On SHE both clients identify one healthy Manager VM. |
| Shared storage | The intended data domain is Active and usable from each host. |
| VM networking | Both host mappings match the plan, the guest uses the intended vNIC profile, and the agreed guest checks succeed before and after migration. |
| Oracle Linux template | The staged OVA matches the publisher and the intended template/version is registered on the planned storage. |
| Running test VM | A distinct VM boots from that template. Guest identity, boot, disk, filesystem, DNS and endpoint results are recorded. |
| Live migration | The observed destination and original VM and boot agree. Record the measured service result, including any interruption or missed sample. |
| Planned maintenance | The selected host is clear, enters Maintenance and returns Up. Host readiness, Manager access and guest health are verified. SHE also requires independent evidence of Engine placement and HA participation. |

For each outcome record what was expected, what was observed and any failures, blocks or untested items. The bounded maintenance exercise covers a planned state change and return. Patching, host reboot, forced failure and HA/failover testing require distinct procedures and acceptance criteria.

## Save, resume and validation

After running the startup cell, choose Practice or Customer deployment. Practice can generate and repeat supported synthetic profiles with fresh readings. Customer deployment requires manual evidence and confirmation of an approved records folder outside the project. Save and restart the kernel to change modes. The administrator saves the JSON at each stopping point and records its path, topology and stage. The HTML export gives a teammate a readable snapshot. Reopening the JSON in a fresh kernel retains completed actions and their history. Current readiness can expire overnight. Renew the due upstream readings and the destination guest checks before continuing into maintenance. Preserve the original move, boot identity and monitoring samples. The saved-timeline option is limited to the eligible synthetic SHE rehearsal. [Next-day steps for either path](../README.md#next-day-resume)

VS Code clean-clone rehearsals exercised both topologies, fresh-kernel reopen and continuation. Next-day rehearsals renewed expired migration evidence and reached the appropriate maintenance plan on both paths. The 4 MiB writer also rejected a one-byte-over-limit save, after which a fresh kernel reopened the last good file with its original events. An unsaved observation belongs in the operator's notes before a restart. [Save recovery instructions](NATIVE_HOST_MAINTENANCE.md#reopen-after-an-overnight-break-or-a-size-warning)

These are results from local synthetic records. Site-specific platform qualification, live deployment validation, actual availability and recovery evidence remain open.

## Site qualifications and related runbooks

- Start with installed **Oracle Linux 8 or 9 Minimal Install** systems, preconfigured hostnames, addresses, DNS and synchronized clocks. Shared storage should already be provisioned and presented. The administrator verifies those facts and creates the OLVM data domain during the exercise.
- Qualify exact role-specific releases, kernel, appliance sizing, repository/mirror access and storage/network policy against the actual build. The standalone OL8 reference path has a defined sequence. An OL9 standalone Manager still needs resolution of the package/precheck order. An OL8 Manager paired with an OL9 host requires separate Manager repository-refresh qualification. Both physical SHE hosts must meet the qualified same-release requirement. [Platform qualifications](SOURCES.md#readiness-source-qualifications) · [Native deployment boundaries](NATIVE_DEPLOYMENT.md#qualification-stops)
- Start with general installation. Locally booted hosts are the proposed baseline for the first general-install examples. Host boot from SAN is the first proposed extension, with private boot-LUN identity, path verification and boot recovery. Earlier SAN-specific installer code remains reference material. Broader migration or conversion, routine administration, backup/restore and disaster recovery each need separate runbooks.
- The PoC uses bounded storage, networking, one Oracle Linux test VM, one migration and one planned host cycle. Additional applications, complex topologies, resilience tests or performance claims need their own scope and evidence.

## Required completion deliverables

Customer handoff and a real deployment pilot are deferred. Their scope, environment, schedule and acceptance arrangements remain to be agreed. The notebook already records issues and verified corrections for later use.

| Future customer deliverable | What it must provide |
| --- | --- |
| Prerequisite-check script | Independently runnable checks for subsequent deployments, with role assumptions, interpreted results and any manual checks identified. |
| Deployment and troubleshooting documentation | Deployment choices, observations, issues, investigation, attempted fixes, verified outcomes and outstanding items with appropriate private evidence references. |
| Installation script derived from the session | A customer-controlled script based on reviewed native steps, inputs and results. Define coverage, configurability, secret handling, reuse and repeatability tests before delivery. Keep failed attempts in the troubleshooting record. |

Delivery of these materials remains part of the overall project goal. The customer chooses whether to execute either script. Keep operational inventories, credentials, populated notebooks and customer records in their approved storage. [Reusable source map and gaps](SOURCES.md)
