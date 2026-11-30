# OLVM PoC Assistant

Guide customers through native Oracle Linux Virtualization Manager (OLVM) installation, verification, and troubleshooting, with a record of what was learned. Customers launch the notebook themselves; the administrator performs the guided actions and the SC acts as a coach. The notebook does not require AI access or a Codex plugin.

**Team overview:** the [four-page quick guide (PDF)](output/pdf/OLVM_PoC_Assistant_Team_Guide.pdf) summarizes the project, both deployment architectures, current notebook screenshots, and getting started in VS Code.

## Quick start — open the notebook in VS Code

**New to Jupyter? Follow the [short installation and access guide](docs/GETTING_STARTED_JUPYTER.md).** You do not need a separate Jupyter server.

1. **Install the tools:** VS Code, Python 3.10 or newer, and Microsoft's **Python** and **Jupyter** extensions, using your organization's software installation process.
2. **Get the project:** clone the repository below, or download and extract its ZIP from [GitHub](https://github.com/UncleRedBeard/OLVM_PoC_Assistant). In VS Code, choose **File → Open Folder** and open the project root, keeping `notebooks` and its helper files together. Trust only contents you have reviewed.

   ```bash
   git clone https://github.com/UncleRedBeard/OLVM_PoC_Assistant.git
   ```

3. **Create the notebook environment:** use the Command Palette's **Python: Create Environment → venv**, select your Python interpreter and use `.venv`. Skip package installation if prompted. Open a new terminal with that environment activated and, from the project root, run:

   ```bash
   python -c "import sys; print(sys.executable)"
   ```

   Confirm the printed path is inside the project's `.venv`, then install the notebook dependencies:

   ```bash
   python -m pip install -r notebooks/requirements.txt
   ```

4. **Open and run:** open [notebooks/olvm_poc_assistant.ipynb](notebooks/olvm_poc_assistant.ipynb), select the `.venv` kernel, read the introduction, and run the code cell below **Start the interactive readiness workflow**.
5. **Choose your deployment:** in **Checkpoint A → 1 · Plan**, select **three-node standalone Manager (preferred)** or **two-node self-hosted engine (SHE)**. The matching architecture diagram appears. Follow the notebook guidance, or use a clearly labeled synthetic practice scenario to explore it.

**Trying the companion for the first time?** Choose **three-node standalone Manager** and open **Practice by hand · sample build sheet and first check** in **1 · Plan**. Enter the example in the blank form. In **2 · Checks**, choose the synthetic evidence origin before entering practice readings. Carry the same plan forward using each tab's continuation control. Starting a separate synthetic scenario creates a different practice history.

**To try two-node SHE afterward**, save the standalone JSON and copy its full path. Restart the notebook kernel, run the startup cell and confirm **Choose deployment…** appears. Select SHE and open **Practice by hand · two-node SHE build sheet**. Host01 creates the Manager VM. Host02 joins through **Hosted Engine → Deploy**. Verify the same healthy Manager and both **Up** host rows before continuing. [Saving and resuming a walkthrough](#records-and-sharing)

**Ready to begin:** the deployment dropdown and selected architecture are visible. Administrators run native OLVM actions outside the notebook and supply their results; the notebook records and evaluates evidence. For missing modules or widget controls, see the [setup troubleshooting tips](docs/GETTING_STARTED_JUPYTER.md#open-the-notebook).

**Three-node standalone walkthrough.** Start with a blank plan for the dedicated Manager and two KVM hosts. Follow the commands and capture instructions alongside each applicable Checkpoint A check, then use Checkpoint B to prepare each node. In **Deploy and verify**, review Manager setup, select the data center and cluster, and enroll host01 and host02 individually. Finish when the record shows current evidence for both distinct hosts **Up** in the intended cluster. Run shell commands on the named customer machine; portal steps use the administrator's browser. The OL8 reference path requires a qualified site build and content route. An OL9 Manager requires resolution of the package/precheck order. Pairing an OL8 Manager with an OL9 host requires separate qualification of the Manager repository refresh before enrolling that host.

**Continue from both hosts Up.** For the standalone or two-node SHE NFS walkthrough, return to Checkpoint B and prepare the assigned VM-data export on each host. Reconcile the deployment, then use **Storage and networks** to create one NFS data domain, verify both managed connections, define the VM network and vNIC profile, and map host01 and host02 in order. Each check shows what to run or click and which fields take the results. On SHE, open the saved deployment in **Storage and networks → Open / preview record → Continue historical deployment**. Keep the Manager’s Engine domain separate from VM data. Before and after each host change, use both hosts’ HA reports to verify where the Manager is running. Synthetic practice finishes with host-side evidence for both hosts.

**Create and test the guest on either topology.** In **Template and test VM**, choose **Continue Storage and networks**. If you saved and restarted, use **Open / preview record → Continue saved storage record** with your storage JSON. Verify the Oracle Linux OVA against its published checksum, import the template, and create and boot a distinct test VM. Verify its disk, filesystem, DNS and endpoint, then save the JSON with the guest’s host and boot ID. [Template and test VM walkthrough](docs/NATIVE_TEMPLATE_VM.md)

**Finish three-node standalone.** With the tested guest on host01, choose **Live migration → Continue qualified template/VM**. Move it to host02 and verify the same boot and healthy guest there. In **Host maintenance**, continue the qualified migration, confirm host01 is clear, put it into Maintenance and return it to **Up**. Verify the guest stayed on host02. [Live migration walkthrough](docs/NATIVE_LIVE_MIGRATION.md#1-identify-the-intended-move) · [Standalone host maintenance walkthrough](docs/NATIVE_HOST_MAINTENANCE.md#continue-the-three-node-standalone-exercise)

Record the canonical Manager portal address and path. Keep sign-in redirects, credentials and URL tokens out of evidence. Older JSON records preserve the original evidence and belong in approved private storage.

## Current capabilities

**Move the running guest on two-node SHE.** Open **Live migration → Record path → Open record → Continue qualified schema6 preview** with your saved test-VM JSON. In the SHE walkthrough the test guest starts on host02. Follow the two HA readings and memory checks, start the guest and independent observer monitors, then review one move to host01 alongside the resident Manager. Verify the original boot, storage, DNS and endpoint after the move. Save the JSON and export the HTML to retain the observed results. [Live migration walkthrough](docs/NATIVE_LIVE_MIGRATION.md)

**Return host02 to service on two-node SHE.** Open the saved migration in **Host maintenance**. Follow the host02 already-clear route with the guest and Manager on host01. The notebook supplies the commands, portal steps and fields for verifying both hosts before, during and after the cycle. The saved synthetic example can run on its original practice timeline. [SHE maintenance walkthrough](docs/NATIVE_HOST_MAINTENANCE.md#continue-the-two-node-she-exercise)

**Status — 22 November 2026:** the notebook implements the interactive opening, Checkpoint A baseline readiness, Checkpoint B preparation, Deploy and verify, Storage and networks, Template and test VM, Live migration, and Host maintenance for both deployment choices. It retains observations, native outcomes, issues and corrections, with local save/reopen and static HTML export. The earlier workflow through Storage and networks was accepted for bounded local synthetic use after 175 offline tests and native VS Code validation. The schema 6 extension is implemented and locally validated: the corrected combined suite passed 265 offline tests, and both topology paths passed bounded synthetic checks in native VS Code on 21 November 2026. Exact environment qualifications and live deployment remain unverified.

The notebook also includes a six-stage **Live migration** tab with an immutable template/VM seed, one-attempt review, same-operation reporting, bounded monitoring, destination guest checks and local JSON/HTML records. Its corrected combined offline suite passed 325 tests in 1271.279 seconds; independent review and bounded synthetic native VS Code acceptance are complete for both topologies. Synthetic examples remain **Practice only**.

## Current development priorities

As of 22 November 2026, the template/test-VM, live-migration and
planned-host-maintenance notebook implementations are accepted for bounded local
synthetic use for both standalone Manager and SHE. Their walkthroughs and evidence
designs remain authoritative. The integrated notebook sequence is template/VM,
live migration, then planned maintenance.

Customer handoff, including script delivery and final documentation packaging, and
real deployment validation are **deferred; scope and timing TBD**. They do not block
this notebook development phase. Keep issue/troubleshooting evidence capture,
source qualification and local synthetic/native VS Code validation in active work.
Deferred live testing remains unverified; notebook completion is not a claim of
successful deployment or full PoC acceptance. See the
[current priorities](docs/PROJECT_BRIEF.md#current-priorities-and-deferred-work).

## Start here

- [Project brief](docs/PROJECT_BRIEF.md): approved scope, decisions, boundaries, and remaining work.
- [Sources and gaps](docs/SOURCES.md): reusable references, evidence limits, and outstanding source/environment qualifications.
- [Readiness design](docs/READINESS_DESIGN.md) and [checklist](docs/READINESS_CHECKLIST.md): approved per-role checks, notebook flow, evidence states and source qualifications for both topologies.
- [Native preparation walkthrough](docs/NATIVE_PREPARATION.md) and [Checkpoint B design](docs/CHECKPOINT_B_DESIGN.md): approved preparation guidance and stage/evidence design; target validation remains future work.
- [Native deployment walkthrough](docs/NATIVE_DEPLOYMENT.md) and [deployment workflow design](docs/DEPLOYMENT_WORKFLOW_DESIGN.md): approved guidance and design for standalone/SHE setup, Engine verification and two-host enrollment. The linked verification layer and schema 4 are implemented and locally tested with synthetic evidence.
- [Native storage/networking walkthrough](docs/NATIVE_STORAGE_NETWORKING.md) and [notebook design](docs/STORAGE_NETWORKING_WORKFLOW_DESIGN.md): approved VM-data storage and host-side VM networking guidance, implemented in the Storage and networks tab and locally tested with synthetic evidence.
- [Native template/test-VM walkthrough](docs/NATIVE_TEMPLATE_VM.md) and [notebook evidence design](docs/TEMPLATE_VM_WORKFLOW_DESIGN.md): approved, source-checked continuation from host-side storage/networking through template import, new VM creation and guest checks; schema 6 and the five-stage notebook segment are implemented and locally validated with synthetic evidence.
- [Native live-migration walkthrough](docs/NATIVE_LIVE_MIGRATION.md) and [evidence design](docs/LIVE_MIGRATION_WORKFLOW_DESIGN.md): approved one-test-VM migration segment for both topologies, with destination guest checks and honest interruption evidence; schema7 and its schema6 integration are implemented and locally validated with synthetic evidence.
- [Native planned-host-maintenance walkthrough](docs/NATIVE_HOST_MAINTENANCE.md) and [evidence design](docs/HOST_MAINTENANCE_WORKFLOW_DESIGN.md): approved one-host evacuation/maintenance/return cycle for standalone and SHE; schema8 and its seventh-tab integration are implemented and accepted for bounded local synthetic use.
- [Getting started with Jupyter in VS Code](docs/GETTING_STARTED_JUPYTER.md): short installation and access guide.
- [OLVM PoC notebook](notebooks/olvm_poc_assistant.ipynb): open locally for guided readiness, preparation, deployment, storage/network verification, template/test-VM guest checks, live migration and planned host maintenance, with synthetic practice scenarios.

The approved general-installation scope covers **self-hosted engine (SHE) plus standalone Manager**, with distinct installation paths. PoC success includes an Engine and two KVM hosts, shared data storage, VM networking, Oracle Linux template import, VM creation, live migration, and a planned host-maintenance cycle; see the [success criteria](docs/PROJECT_BRIEF.md#approved-poc-success-criteria). The deferred customer handoff backlog retains a prerequisite-check script for future deployments, documentation of issues and troubleshooting addressed, and an installation script derived from the assistant session's inputs and outputs; scope and timing are TBD. See the [required handoff deliverables](docs/PROJECT_BRIEF.md#required-completion-deliverables). Script delivery is required; subsequent execution is customer-controlled.

The experience is interactive. It introduces OLVM, PoC coverage, and success criteria, then asks the administrator to choose **three-node standalone Manager (preferred/default)** or **two-node SHE** before showing the matching architecture diagram. See the [opening experience](docs/PROJECT_BRIEF.md#interactive-opening-experience). The notebook now includes template import, new test-VM creation and guest checks. The Live migration tab now follows template/VM verification; it is accepted for bounded local synthetic use. The Host maintenance tab follows Live migration and is accepted for the same bounded local synthetic scope.

The preferred presentation format is a **Jupyter notebook opened by the customer in VS Code using Microsoft's Jupyter extension**. Customers launch it themselves; the SC remains a coach and support facilitator. The getting-started guide covers installation and access only. Windows-specific setup and Windows-administrator onboarding are outside the current focus.

The starting nodes already have **Oracle Linux 9 or 8 Minimal Install**, with hostnames, IP addresses, DNS, and time synchronization configured. Shared storage is expected to be provisioned and presented to the intended hosts beforehand; storage-domain creation remains part of the PoC. The assistant guides the administrator through readiness checks and interprets the results they provide. Exact release and kernel eligibility must be verified for the chosen roles before deployment.

The working release order is **general OLVM installation first**, followed by a **host boot-from-SAN extension**. Broader migration, routine administration, and disaster recovery belong in separate related runbooks.

Each installation step should explain its purpose, prerequisites, operator decisions, native action, expected observations, verification, and safe stopping/recovery boundaries. A successful command or healthy status alone is not acceptance evidence.

## Records and sharing

Save in the tab where you last recorded evidence. Copy the full **JSON** path from the save confirmation before exporting HTML. Keep the topology and stage with that path, for example, “Standalone — tested VM” or “SHE — host02 returned Up.” The JSON resumes the session. The HTML is a readable snapshot.

| Tab that saved the record | Save | Resume in a freshly run notebook |
| --- | --- | --- |
| Checkpoint A → 3 · Review and files | Save new record | Choose its JSON filename under **Saved local record**, then **Reopen selected** |
| Checkpoint B → 5 · Review and files | Save new B record | Paste the JSON path in **Local record path**, then **Open local record** |
| Deploy and verify | Save new local record | Paste the JSON path, then **Open record / preview** |
| Storage and networks | Save new record | Paste the JSON path, then **Open / preview record** |
| Template and test VM | Save new record | Paste the JSON path in **Local record path**, then **Open / preview record** |
| Live migration or Host maintenance | Save JSON | Paste the JSON path into the same tab, then **Open record** |

After reopening, check the saved host and guest identities and action history. Start a new observation cycle and collect the current readings requested by that tab. Leave completed native actions in history. To advance directly from a qualified saved stage, use the *next* tab's preview and continuation controls as described in its walkthrough.

**Returning after a completed migration?** If Host maintenance lists stale readings, reopen the migration JSON, verify the guest on its recorded destination, and save the renewed evidence. If a save reaches **4 MiB**, keep the last successfully saved JSON and copy any unsaved observations into your notes. [Next-day migration steps](docs/NATIVE_LIVE_MIGRATION.md#resume-the-day-after-a-completed-migration) · [Recover the last saved file](docs/NATIVE_HOST_MAINTENANCE.md#reopen-after-an-overnight-break-or-a-size-warning)

Keep populated worksheets, credentials, environment inventories, logs, native answer files, and customer correspondence in approved operational storage outside this project. References here describe reusable material; they do not authorize publication or reuse of customer records.

The conservative `.gitignore` allows only explicitly listed reusable documentation, notebook, helper, dependency, and test files. Notebook session JSON and HTML exports under `notebooks/.poc-sessions/` remain ignored. Notebook saves can embed widget state: clear outputs and review notebook metadata before sharing. Keep local coordination instructions and customer source material excluded, and review the actual content and destination before publication.

## Notebook checks and validation

From the project root, with the notebook environment activated, run `python -m unittest discover -s tests -v`. These offline checks use synthetic data and do not contact OLVM hosts. The notebook launches [host_maintenance_ui.py](notebooks/host_maintenance_ui.py), composing the preserved [live_migration_ui.py](notebooks/live_migration_ui.py), [template_vm_ui.py](notebooks/template_vm_ui.py), [storage_network_ui.py](notebooks/storage_network_ui.py), [deployment_ui.py](notebooks/deployment_ui.py), [preparation_ui.py](notebooks/preparation_ui.py) and [readiness_ui.py](notebooks/readiness_ui.py). The original [poc_workbook.py](notebooks/poc_workbook.py) retains its helper API and legacy-record support.

In **Checkpoint A**, use the **Plan**, **Checks**, and **Review and files** tabs in order. Record each observation with its actual observation time, origin, reviewer and rationale within a named verification cycle. Save or export after recording or explicitly discarding unfinished edits. Changes and reopened records invalidate previous readiness; a reopened record requires a new cycle and fresh observations. Legacy single-check records open only as historical previews. Complete synthetic examples remain prominently labeled **Practice only**; mixed provenance cannot establish real readiness. In Checkpoint B, P01–P04 are evaluated for the selected next action. Managed storage connections remain **Not due yet** before their native event and become mandatory afterward, independently for each host/resource. Known failures cannot be deferred.

**Latest local validation:** the corrected Host maintenance combined suite passed 488 offline tests in 1630.565 seconds; required bounded synthetic native VS Code checks and hub acceptance are complete for both topologies. The corrected Live migration suite previously passed 325 offline tests in 1271.279 seconds, with independent review and bounded synthetic native VS Code checks complete for both topologies. Its earlier R01 checkpoint passed 317 tests in 971.629 seconds. The workflow through Template and test VM previously passed 265 offline tests in 527.737 seconds and bounded synthetic VS Code checks on 21 November 2026. Earlier stage-specific test counts below are historical checkpoints, not competing totals. Direct entry, fixture-assisted scenarios, human report review and validation limits are distinguished in the [Host maintenance validation](#planned-host-maintenance-continuation). No live OLVM deployment was performed as part of these checks.

<details>
<summary>Historical validation: opening experience and Checkpoint A (17–18 November 2026)</summary>

The expanded Checkpoint A workflow passed 35 offline tests covering both topologies, evidence/state rules, import validation and widget transitions. On 18 November 2026, its native VS Code walkthrough verified both diagrams and role inventories, grouped evidence entry, failed and missing checks, immediate invalidation after topology and planned FQDN changes, and save/restart/reopen stale handling. Complete synthetic examples showed 47/47 standalone and 46/46 SHE observations passing while remaining **Practice only — would be ready for native preparation**. The exported HTML summary, diagram and expanded evidence were visually reviewed in VS Code's integrated browser. The walkthrough reused the isolated macOS arm64 environment with VS Code 1.147.0, Python 3.13.7 and `ipywidgets` 8.1.9. No host observations or deployment actions were performed; these results validate only this local synthetic notebook experience.

On 17 November 2026, a synthetic walkthrough in native VS Code verified both architecture choices, evidence interpretation and invalidation, save/reopen across a kernel restart, and HTML export. The exported record was visually reviewed in VS Code's integrated browser. The tested environment was macOS arm64, VS Code 1.146.0, Python 3.13.7 in a fresh `.venv`, Microsoft Python 2026.10.0 and Jupyter 2025.9.1, `ipykernel` 7.4.0, and `ipywidgets` 8.1.9. This historical walkthrough verified the original single-check notebook experience only; it does not establish live OLVM readiness or compatibility across other environments.

</details>

## Checkpoint B preparation

Open **Checkpoint B · Preparation** and select **Create B from current A** to continue from the current A review. Then qualify exact software/content manifests, and choose an available stage. Use labeled fields for actual versions, booted kernels, precheck findings and protocol-specific storage observations. The linked native walkthrough explains actions and stopping points. Record an external native action only after performing it yourself; a recorded outcome never substitutes for missing host evidence.

Keep the initial A and precheck receipts as historical evidence. Refresh current A dependencies after changes; edits to linked A immediately invalidate B until reconciled. Issues retain expected/observed conditions, impact, owner, correction decisions, actual attempt times/results and fresh recheck references. A failed correction or comment cannot resolve an issue.

B saves new schema 3 records and escaped static HTML. Reopened records preserve observation times and require a new cycle. Schema 2 opens as historical A; explicit draft creation copies its plan without creating B evidence. Schema 1 is historical preview only. The bounded parser rejects conflicting bindings, invalid references, unsupported source/rule revisions, malformed timestamps and oversized records. Records are limited to 4 MiB; preserve a full record and start a separately qualified continuation when limits are reached.

A complete synthetic OL8 practice path exercises the workflow without qualifying a real deployment. OL9 standalone precheck/package ordering, affected FIPS configurations, excluded role/kernel combinations and unqualified appliance contents remain explicit stopping points. Customer prerequisite and installation scripts remain separate deliverables.

<details>
<summary>Historical validation: Checkpoint B (18 November 2026)</summary>

On 18 November 2026, all 68 offline tests passed, including the preserved A tests, both preparation lifecycles, protocol-specific storage, strict persistence, issue resolution and UI draft handling. In native VS Code 1.147.0 with Python 3.13.7 and `ipywidgets` 8.1.9, both synthetic paths reached independent host-storage completion. A local test harness supplied repetitive synthetic fields through the product controls; direct keyboard entry separately verified a wrong running-kernel failure and original precheck receipt selection. Restart/reopen preserved timestamps and required fresh observations; host02 rechecking left host01 stale. Identity changes and the unresolved OL9 ordering qualification visibly blocked readiness. Historical A preview retained the active B record. New JSON and HTML files were generated after correcting a repeated-resolution defect; Shawn manually confirmed the exported topology summary, stage, host-storage results, native-action table and resolved issue/correction history were readable after browser policy blocked automated local-file inspection. These observations cover local synthetic behavior only, not a live installation or certification of the qualified manifests.

</details>

## Deploy and verify

The third notebook tab adds the supplied-evidence deployment flow for standalone Manager and SHE. Continue the current preparation record, record intended identities and qualified choices, capture a pre-action review, then record the actual native outcome. The administrator runs each native procedure outside the notebook. Independently verify the Engine, placement and each host; SHE additionally requires both Engine-storage access references and coherent participant views. Continue to the implemented **Storage and networks** tab for VM-data storage and host-side VM networking. Continue to **Template and test VM** for the implemented schema 6 extension. The Live migration tab and schema 7 are implemented, accepted for bounded local synthetic use. The Host maintenance tab and schema 8 are implemented and accepted for bounded local synthetic use; scripts remain deferred.

Pre-action reviews preserve the evidence available before a change. A late report retains its actual outcome; an expired-at-start or missing review remains unqualified. Issues preserve actual correction attempts and require fresh bound rechecks. Linked preparation drafts block review; settle them in A/B, then select **Reconcile preparation**. New deployment records use schema 4; schema 1/2/3 imports remain historical previews, with explicit empty continuation from B. Reopen requires a new observation cycle and fresh evidence.

<details>
<summary>Historical validation: Deploy and verify (19 November 2026)</summary>

On 19 November 2026, the initial 96-test offline suite passed, including the preserved 68-test A/B baseline. Native VS Code exercises covered both synthetic topology paths, delayed versus expired-at-start reviews, conditional placement, missing/wrong identity evidence, corrections and fresh rechecks, linked-edit invalidation, historical imports, transactional rejection, and save/restart/reopen. Repeated values were fixture-assisted; reviewer/rationale, outcome details and wrong Engine identity were entered directly in product forms. A fresh cycle alone left results stale; recollecting Engine, placement and host02 evidence left host01 stale with its original time. The unresolved OL9 ordering qualification still blocked a new review. Shawn confirmed both static reports readable, including host/storage rows, receipt timing, correction history and long-ID wrapping. The tested native environment was macOS 26.7.2 arm64, VS Code 1.147.0, Python 3.13.7, ipykernel 7.4.0 and ipywidgets 8.1.9. These observations establish local synthetic behavior only; live OLVM validation and full PoC acceptance remain separate.

Subsequent review identified three correctness gaps: late-reconciled prerequisite changes could qualify an earlier action, repeated equal-time invalidations could leave deployment evidence current, and schema 4 could accept future embedded preparation timestamps. Corrections now use effective change timing, propagate revision/cycle invalidation, and validate embedded chronology without changing schema 3. Actual outcomes and original observations remain preserved; ambiguous earlier changes yield an unqualified outcome. At that checkpoint, all 111 offline tests passed, including 15 added regression tests and positive neighboring cases. Focused fixture-assisted native revalidation passed for both topology timing paths, repeated equal-time invalidation, and rejected future-dated imports preserving the active record and draft. Both complete synthetic JSON/HTML exports were regenerated with the corrected runtime. The earlier direct-entry and human readability evidence remains separately attributable to the unchanged controls and report layout.

The corrected notebook experience was accepted on 19 November 2026 for this bounded local synthetic scope.

</details>

## Storage and VM networking

The approved [native walkthrough](docs/NATIVE_STORAGE_NETWORKING.md) covers VM-data storage and host-side VM networking for both deployment paths, with independent access evidence from each host and management-connectivity safeguards. The [notebook design](docs/STORAGE_NETWORKING_WORKFLOW_DESIGN.md) defines the approved checks, native-outcome records, prerequisite reviews, issue/recheck flow and schema 5 compatibility. The walkthrough and evidence design were approved on 19 November 2026. The Storage and networks tab and schema 5 continuation were accepted on 20 November 2026 for bounded local synthetic use. Source/build qualifications remain explicit. The template/VM extension is implemented and passed offline and bounded synthetic native VS Code checks on 21 November 2026. The Live migration tab and schema 7 are implemented, accepted for bounded local synthetic use. The Host maintenance tab and schema 8 are implemented and accepted for bounded local synthetic use. Scripts remain deferred.

Continue the current deployment record, explicitly adopt intended storage/network bindings, and capture a review for the next qualified native action. Record actual outcomes and effects, then supply SN01–SN10 observations and each host's P04 preparation/access evidence. New-domain creation requires unused new intent; an explicit existing-state inspection can qualify a preexisting attachment without fabricating a native operation. Host01 must return operational with current management and storage evidence before host02 changes.

Schema 5 retains the immutable deployment seed and every extension event. All events carry an origin; any retained synthetic evidence keeps the result Practice only, including synthetic issues or corrections. Failed imports preserve active work and unfinished forms. Reopening preserves original observation times and requires a current cycle and new evidence. Save and static HTML export include independent host results, actual outcomes, prerequisite timing and issue history.

Automated coverage includes both deployment choices and NFS/iSCSI/FC, qualified transient states, host sequencing, failed/partial outcomes, effective change times, correction/recheck boundaries, strict imports and immutable provenance. The final corrected runtime passed the 175-test suite, including the preserved 111-test baseline, and focused independent model, record and UI review.

<details>
<summary>Validation details: Storage and networks (20 November 2026)</summary>

On 20 November 2026, the initial native VS Code exercises completed both synthetic paths, with one domain operation and ordered host changes. Storage intent, prerequisite review, outcome details, wrong domain/mapping evidence and a fresh mapping recheck were entered directly; repetitive data and lifecycle scenarios were fixture-assisted. Timing, peer asymmetry, partial-apply blocking, mixed provenance, rejected imports and kernel-restart/reopen preservation passed. The initial saved JSON records replayed successfully. The existing project kernel used Python 3.13.7, ipykernel 7.4.0 and ipywidgets 8.1.9 on macOS 26.7.2 arm64. The renamed main notebook was executed directly, its introduction and both topology diagrams were visually checked, and all four workflow tabs remained available. Explicit schema 4 continuation preserved its seed and created an empty schema 5 extension. Four exported reports were manually confirmed readable, covering SHE action/receipt timing, stale host01 versus current host02, mapping correction history, and simulated mixed provenance with long references. The standalone report uses the same layout; it was generated and checked structurally but was not included in that visual confirmation. These initial checks were followed by the focused correction checks below. These observations establish neither live OLVM readiness nor full PoC success.

Review corrections preserve the original review and plan for delayed native reports while keeping current attachment placement separate. Observed creation consumes its domain/backing even without observed attachment. Schema 5 rejects forward or mismatched P04 references and distinct record owners sharing an ID. Issue creation, correction and resolution have independent drafts. **Retained evidence and history** shows original observation IDs/times/origins, expected and observed values, actual action effects and qualification, existing-state inspections and immutable history. The new observation/recheck editor has a separate blank collection-time field; copied values do not renew retained evidence.

The corrected runtime passed a fresh full **175-test** suite, including the preserved 111-test baseline, and targeted independent review. Focused native timing, consumed-create gating, separate-draft and rejected-import checks passed. Direct native inspection confirmed the retained metadata, blank new collection time, action details, existing-state inspections and superseded observations are readable, including escaped text and wrapped long references. Seven generated JSON records replayed identically and their paired HTML reports regenerated exactly. The validation notebook was saved. The corrected experience was accepted on 20 November 2026 for bounded local synthetic use. Live OLVM readiness and full PoC acceptance remain unverified.

</details>

## Template and test VM continuation

To continue the two-host SHE NFS walkthrough, paste your saved storage JSON into **Template and test VM → Local record path**, select **Open / preview record**, then **Continue saved storage record**. If the storage record is already active, select **Continue Storage and networks**. The notebook guides the administrator from the publisher’s OVA checksum through a registered template and a tested Oracle Linux guest. It identifies the staging host, Manager VM and test guest separately. Both KVM hosts provide a final HA reading. [SHE administrator walkthrough](docs/NATIVE_TEMPLATE_VM.md#continue-a-two-host-she-record)

The [native walkthrough](docs/NATIVE_TEMPLATE_VM.md) and [notebook design](docs/TEMPLATE_VM_WORKFLOW_DESIGN.md) cover the next bounded segment for both topologies: qualify an Oracle Linux artifact and import route, verify a registered template, create a new VM from it, then verify boot, guest storage and intended networking. Current primary sources were reviewed on 20 November 2026. Exact artifact/build compatibility, capacity and environment qualification remain prerequisites to native use.

The walkthrough and evidence design were approved on 20 November 2026. The approved schema 6 design preserves immutable schema 5 history, records intended versus actual objects and partial effects, and binds guest observations to the actual VM, boot and host. Its separate bounded reader, operation history and five-stage evidence controls are implemented. Independent review, offline tests and native VS Code checks validate the bounded synthetic experience for both topologies. No live template import, VM creation or guest probe has been performed. The approved live-migration design is implemented as the sixth notebook tab and schema 7, accepted for bounded local synthetic use. The Host maintenance tab and schema 8 are implemented and accepted for bounded local synthetic use. Required scripts, final customer handoff and live deployment validation remain deferred, with scope and timing TBD.

**Local validation — 21 November 2026:** the corrected combined suite passed **265 tests in 527.737 seconds**. Integrated native VS Code checks covered standalone and SHE. An exact copy of the main notebook showed all five tabs and each matching diagram after deployment selection; starting practice showed five stages, no template/guest observations and **Practice only**. Direct keyboard entry recorded a wrong checksum, followed by correction through the native form. Repetitive route and scenario entry was fixture-assisted. An actual kernel restart/reopen retained all 26 original events, appended reopen/new-cycle events and left old checks stale. All three exported HTML reports were manually confirmed readable. Gate ordering was checked offline and through fixtures; native checks observed unqualified results. These checks validate local synthetic notebook behavior only, with both completed routes still labeled **Practice only**.

Use **Template and test VM → Continue Storage and networks** or explicitly continue a validated historical schema5 preview. Qualify artifact, register template, create the new VM, boot/check the guest, then review. Record a prerequisite review before the administrator performs each native operation. Use **Same-operation progress** for additional reports of that original operation, preserving its request, receipt and actual start. Bind the new boot explicitly to its start action before recording guest identity. Complete synthetic examples remain Practice only.

For the three-node walkthrough, continue the same record you used to verify both hosts’ NFS access and VM networking. In **New observation**, each TV01–TV10 check explains where to collect evidence and which output belongs in each field. After **Record prerequisite review**, the selected action shows its Manager clicks or guest command. Start with the publisher’s OVA checksum and finish with the running guest’s filesystem, DNS and agreed endpoint results. Keep the VM running for the subsequent migration exercise.

Schema 6 retains the immutable schema 5 seed, exact owner-qualified references and every supplied event. The new reader permits root depth29 while independently retaining the old depth24 subtree validators and all aggregate budgets. Reopened records require a new cycle and fresh observations. A failed file or connectivity probe can use only the documented issue-linked fresh-probe recovery; there is no general mutation/retry route for import, creation or start failures. Every draft group must be explicitly recorded or discarded before saving/exporting.

A postcheck identifies one native execution. An explicit action subject selects that cited original action; otherwise, references to multiple distinct required operations are rejected without changing the record. An action plus its own progress reports remains one operation. A known failed file/endpoint postcheck cannot be cleared by another observation of that same execution, even when the reported action outcome was successful; use the documented issue-linked fresh-probe recovery.

## Live migration continuation

On the three-node standalone path, leave your tested Oracle Linux VM running and choose **Live migration → Continue qualified template/VM**. The six stages show both hosts’ checks, guest commands, a bounded monitor and the reviewed Manager clicks for one move to the peer. After the move, record the actual host and boot ID, a fresh filesystem readback, DNS answers and an endpoint result. **Review evidence** distinguishes the move outcome from sampled interruptions and missing observations.

The sixth tab implements the approved six-stage migration workflow and schema 7 for standalone Manager and SHE. The corrected combined suite passed 325 offline tests; native VS Code validation completed on 21 November 2026. Direct entry recorded failed/corrected host eligibility and review metadata. Native review submission rejected the stale-baseline fixture and accepted the fresh-source fixture. A fixture-prepared same-operation progress report was inspected and submitted through the native form. Fixture-assisted exercises covered both topologies, interruption and missing-coverage outcomes, boot changes, and retained issue/correction history. Independent drafts and rejected imports preserved the active record. An actual kernel restart/reopen retained the original migration and VM start, made current destination evidence stale, and required fresh observations/probes to restore **Practice only** completion. The actual main notebook ran with six tabs and both selected architecture diagrams. The standalone, SHE and retained-issue-history HTML reports were manually confirmed readable; saved JSON and HTML were independently replayed and compared.

These checks validate the local synthetic notebook experience. They do not establish a successful live migration, zero downtime, application availability, or full PoC completion. The administrator continues to perform all native actions outside the notebook. The Host maintenance implementation is accepted for bounded local synthetic use; scripts, customer handoff and real deployment validation remain deferred.

## Planned host maintenance continuation

To continue the three-node standalone walkthrough, open **Host maintenance**. Choose **Continue qualified live migration** or enter the saved migration JSON in **Record path**, click **Open record**, then **Continue qualified schema7 preview**. The plan shows the VM and original boot on host02. Follow the already-clear route after checking host01’s inventory and pinned assignments. Each observation shows where to run the command or open the portal view and which field takes the result. **Show reviewed steps** displays the native action after its current review. The final record shows host01’s return, the guest tests and the two sampled monitoring windows. [Native host maintenance walkthrough](docs/NATIVE_HOST_MAINTENANCE.md)

The seventh **Host maintenance** tab follows a qualified Live migration record for either topology. Select one host, qualify the complete workload inventory and peer capacity, review evacuation and entry, independently observe Maintenance, then review normal return and verify the host and guest. Automatic, separately reviewed manual, and already-clear routes retain their distinct evidence. Both original test-VM and independent Manager monitors require fresh collector status at the actual mutation start.

Schema8 preserves original starts, boots, actual outcomes, correlated child moves, issues and corrections. A known collection failure after qualified entry can permit the first normal Activate with fresh safety facts while retaining incomplete continuity. Synthetic examples remain **Practice only**. The implementation is accepted for bounded local synthetic use; no live maintenance result is claimed.

**Local validation — 22 November 2026:** the corrected combined suite passed **488 offline tests in 1630.565 seconds**, including 325 preserved tests and 163 maintenance tests. Native VS Code checks covered both topologies: direct form entry recorded failed and corrected HM03 observations while retaining both; actual review submissions rejected stopped/stale monitors and expired reviews. Four fixture-assisted monitoring-loss branches rejected old safety facts, then allowed preparation of the first normal Activate review only after fresh facts; those drafts were inspected and explicitly discarded without creating a new Activate receipt or execution. Two returned-loss representatives displayed prepared fixture history with incomplete continuity retained. Representative automatic, manual and already-clear routes, including opposite host directions and SHE Engine placement, were inspected through prepared synthetic fixtures; the full route matrix remains automated coverage.

An actual kernel restart/reopen preserved original maintenance attempts and the historical monitoring cutoff, left current checks stale, and required fresh observations and probes. Independent draft discards and rejected imports preserved unrelated work and the saved record. The actual main notebook was restarted and executed with seven tabs, both selected architecture diagrams and all six maintenance stages. Saved JSON/HTML artifacts were independently audited, and Shawn confirmed five exact HTML reports readable, including architecture, maintenance outcomes, monitoring coverage, retained corrections and text wrapping. These distinct offline, direct-entry, fixture-assisted and human observations validate only local synthetic notebook behavior. They do not establish real OLVM maintenance, uninterrupted availability, HA/failover behavior or full PoC acceptance; scripts, final customer handoff and live deployment validation remain deferred.
