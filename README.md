# OLVM Deployment Companion

A hands-on notebook for an administrator setting up an Oracle Linux Virtualization Manager (OLVM) proof of concept with an SC. At each step the Companion shows **where to work, what command to run or which Manager control to click, and which output belongs in each field**. The administrator operates the environment. The SC coaches decisions and helps investigate unexpected results.

[Illustrated team quick guide (PDF)](output/pdf/OLVM_PoC_Assistant_Team_Guide.pdf) · [Project brief and success criteria](docs/PROJECT_BRIEF.md#approved-poc-success-criteria) · [Returning after an overnight break](#next-day-resume)

## Quick start — open the notebook in VS Code

1. Install VS Code, Python 3.10 or newer, and Microsoft's **Python** and **Jupyter** extensions. The notebook runs in a local Python kernel. [Installation and access guide](docs/GETTING_STARTED_JUPYTER.md)
2. In a terminal, clone the Companion repository. In VS Code, choose **File → Open Folder** and open the resulting `OLVM_PoC_Assistant` folder. Review the contents before granting workspace trust.

   ```bash
   git clone https://github.com/UncleRedBeard/OLVM_PoC_Assistant.git
   ```

3. In the Command Palette choose **Python: Create Environment → venv**, select your Python interpreter and use `.venv`. Skip package installation if prompted. In **Terminal → New Terminal**, run the first command from the project root. Once its output points inside this project's `.venv`, run the second.

   ```bash
   python -c "import sys; print(sys.executable)"
   python -m pip install -r notebooks/requirements.txt
   ```

4. Open the [Companion notebook](notebooks/olvm_poc_assistant.ipynb), select the **.venv** kernel and run the startup cell. [Help if the output is blank](docs/GETTING_STARTED_JUPYTER.md#open-the-notebook)
5. Choose **Practice** for a rehearsal. For **Customer deployment**, first enter the absolute path to an existing, approved records folder outside this project on the kernel computer. Confirm you have approval. Verify access and isolation with the owner of that computer. The folder check cannot establish either.
6. For a blank plan, choose **Checkpoint A → 1 · Plan → Deployment**. Select the three-node standalone Manager (preferred) or two-node self-hosted engine (SHE) to see its diagram. Each tab uses the session’s evidence origin. In Customer deployment, collect and review every reading yourself. Save your JSON and restart the kernel to change modes. Running the startup cell again keeps the current session.

### Practice together

- **New practice** builds a separate synthetic example. Choose a deployment, profile, stage and exercise above the tabs. The notebook evaluates the generated readings without asking you to confirm every PASS. Missing data and wrong-OS examples are available at Checkpoint A. OL9 covers readiness, OL8 with Fibre Channel or iSCSI goes through deployment and OL8 with NFS covers all seven stages.
- **Repeat this profile** repeats the active generated exercise through its furthest stage, even if you changed the setup choices. For workshop histories and custom readings, use **Resume saved practice**. Each run gets fresh readings and its own history. Pick an earlier run under **Run in this kernel** to revisit it. Save any runs you need before restarting.
- **Resume saved practice** opens the JSON you specify with its original history. Expired readings still need renewal. For a custom exercise that Repeat cannot reproduce, keep the original and continue manually. **New blank plan** lets you use the **Practice by hand** build sheet instead.
- For the [illustrated workshop (PDF)](output/pdf/OLVM_Deployment_Companion_Guided_Practice.pdf), choose **Practice** first. Use [Practice records](Practice%20records/) in the clone. Start with **3-node standalone**, then **2-node SHE**. Open each HTML report in a browser and paste the matching JSON path into **Saved JSON**. Click **Resume saved practice** for that stage. If the guide asks you to continue into the next tab, use its Open and Continue controls. Skip earlier instructions to edit the startup cell or select an origin per reading.

## What you will build

| In the guided exercise | Three-node standalone Manager | Two-node self-hosted engine (SHE) |
| --- | --- | --- |
| Manager and hosts | Install the Manager on its own node. Enroll host01 and host02 and verify both **Up** in the intended cluster. | Bootstrap the Manager VM on host01. Enroll host02 using **Hosted Engine → Deploy**. Verify both hosts **Up** and both HA clients reporting one healthy Manager. |
| Storage and VM networking | Create one shared NFS VM-data domain. Verify managed access, the VM network and its host mapping on each host. | Use a VM-data export separate from the Engine domain. Verify both hosts independently and recheck the Manager around host network changes. |
| Template and guest | Verify the Oracle Linux OVA, import the template and create a distinct VM. Boot and test it on host01. | Verify and import the OVA, then boot and test the new VM on host02. The Manager stays on host01. |
| Live migration | Move the guest **host01 → host02**. Verify the same VM and boot, filesystem, DNS and agreed endpoint on host02. | Move the guest **host02 → host01**. Verify the same guest checks and both HA clients' view of the Manager on host01. |
| Planned maintenance | Put the cleared **host01** into Maintenance, activate it and verify **Up**. Confirm the guest remains healthy on host02. | Put the cleared **host02** into Maintenance, activate it and verify **Up**. Confirm the guest and single healthy Manager remain on host01. |

### Checkpoint B preparation

Begin with Oracle Linux **Minimal Install** on the planned nodes. Hostnames, IP addresses, DNS and time synchronization should be configured and shared storage presented. Checkpoint A verifies these prerequisites. Checkpoint B guides role-specific preparation and records each actual package transaction. Qualify the precise release, kernel and repository path for each role. [Readiness checklist](docs/READINESS_CHECKLIST.md) · [Native preparation](docs/NATIVE_PREPARATION.md)

### Deploy and verify

Follow the branch for your Manager type. The standalone OL8 reference requires a qualified build and content route. For an OL9 standalone Manager, resolve the package/precheck order before installation. An OL8 Manager with an OL9 KVM host requires separate qualification of the Manager repository refresh before enrollment. For SHE, qualify the same host release on both physical hosts and the dedicated Engine storage. [Native deployment](docs/NATIVE_DEPLOYMENT.md)

### Storage and VM networking

After both hosts show **Up**, prepare VM-data on each host in Checkpoint B and reconcile the deployment record. In **Storage and networks**, verify both managed connections, then create the VM network and vNIC profile and record the mapping on host01 and host02 in order. [NFS and VM networking walkthrough](docs/NATIVE_STORAGE_NETWORKING.md)

### Template and test VM continuation

Select **Template and test VM → Continue Storage and networks**. Complete **Intended plan → Record qualified plan**, then select **Verification cycle → Open fresh cycle**. Open **New observation → TV01**. On the selected **KVM staging host**, open Bash and identify the exact staged file. These commands come from the notebook.

```bash
hostname -f
read -r -p 'Full absolute path of the staged OVA: ' ova
realpath -e -- "$ova"
basename -- "$ova"
stat -Lc '%s' -- "$ova"
sha256sum -- "$ova"
```

Enter the `stat` integer in **actual bytes**, the canonical path in **staging path** and the first 64 hexadecimal characters from `sha256sum` in **observed digest**. Copy **expected digest** independently from the publisher's matching OVA catalog row. A mismatch holds the import. Retain the mismatch and record the corrected reading before proceeding. After review, follow **Compute → Templates → Import**, create a separate VM from the registered template, boot it and test it from the guest console. [Template and guest walkthrough](docs/NATIVE_TEMPLATE_VM.md)

![TV01 field guide showing which catalog and staging-host results to enter](docs/images/ova-output-fields.png)

### Live migration continuation

Choose **Live migration → Continue qualified template/VM**. Record the guest identity and both hosts' current state, start the planned monitoring, and review the move before acting in Manager. On the destination, verify the original boot and repeat guest checks. Keep failed or missed samples alongside the recorded move. [Native migration walkthrough](docs/NATIVE_LIVE_MIGRATION.md)

### Planned host maintenance continuation

With the migration still current, choose **Host maintenance → Continue qualified live migration**. Confirm the host to clear and where the guest and Manager belong. Record the reviewed Maintenance and Activate operations once each. Verify both hosts **Up**, original guest placement and service after return. [Standalone procedure](docs/NATIVE_HOST_MAINTENANCE.md#continue-the-three-node-standalone-exercise) · [SHE procedure](docs/NATIVE_HOST_MAINTENANCE.md#continue-the-two-node-she-exercise) · [Local validation results](#notebook-checks-and-validation)

## Records and sharing

Save in the tab where you recorded the latest evidence. Copy its **JSON** path from the confirmation and label it with the topology and stage. The JSON is the resumable record. **Export HTML** makes a static report for reading. Reopened records preserve the original actions, issues and corrections. Start a new cycle for observations that need to be current.

| Tab that saved the record | Save | Open it again after running the startup cell |
| --- | --- | --- |
| Checkpoint A → 3 · Review and files | Save new record | Choose the JSON under **Saved local record**, then **Reopen selected** |
| Checkpoint B → 5 · Review and files | Save new B record | **Local record path → Open local record** |
| Deploy and verify | Save new local record | **Open record / preview** |
| Storage and networks | Save new record | **Open / preview record** |
| Template and test VM | Save new record | **Local record path → Open / preview record** |
| Live migration or Host maintenance | Save JSON | In the same tab, **Record path → Open record** |

Keep customer records, logs and credentials in approved operational storage. Review and clear notebook outputs and embedded widget state before sharing a notebook. The example screenshots use synthetic records.

## Next-day resume

1. Start a fresh project kernel and run the startup cell. In **Host maintenance → Record path**, paste yesterday's **migration JSON**, choose **Open record**, then **Continue qualified schema7 preview**. A message such as the one below lists checks whose evidence has expired. The recorded move is still in the history.
2. Open that same JSON in **Live migration**. Confirm the original guest, boot and destination. If the upstream checks have expired, click **Check both hosts → Save retained storage JSON** and open the result in **Storage and networks → Open / preview record**. Renew due readings in **Checkpoint A**, then choose **Refresh current A dependencies** in B, **Reconcile preparation** in Deploy and verify, and **Reconcile deployment** in Storage and networks. Start fresh cycles, record both hosts' readings and save the qualified storage JSON. In the original migration record, select **Review and migrate → Record event → upstream-refresh**, enter that path in **Schema5 record path** and choose **Record exact schema5 refresh**.
3. In **Live migration → Check both hosts**, confirm the cycle phase is **destination**, enter the new start and expiry within the upstream evidence window and click **Record cycle**. Open **Establish guest baseline** to enter the destination readings. Refresh the Manager and host readings (LM01–03), guest placement, boot and disk (LM06–07), fresh file probe (LM08), guest networking and DNS (LM09), and fresh endpoint probes (LM10). Keep the original migration and LM11 monitoring samples, including any misses. Choose **Save JSON** and copy the new migration path.
4. In **Host maintenance**, open that new JSON and choose **Continue qualified schema7 preview**. On standalone, verify **host01** as the maintenance host with the guest on host02. On SHE, verify **host02** with the guest and healthy Manager on host01. **Practice on saved timeline** is a separate rehearsal option for a wholly synthetic SHE history with both VMs on host01. Ordinary resume uses the current clock. [Detailed renewal steps](docs/NATIVE_LIVE_MIGRATION.md#resume-the-day-after-a-completed-migration)

![Host maintenance lists stale LM01, LM02 and LM03 evidence when continuing yesterday's migration](docs/images/next-day-migration.png)

**If Save JSON fails at the 4 MiB limit (4,194,304 bytes)** in **Live migration** or **Host maintenance**, copy any unsaved reading or draft into your issue notes before restarting.

- **The error names a last successful JSON.** Copy that path, restart the project kernel and run the startup cell. In the tab that saved the record, use **Record path → Open record**. Compare its last event, VM and host with your notes. A full record with no room for the reopen event opens for historical review.
- **This segment has no saved or reopened JSON.** Keep its upstream JSON and the unsaved notes together for review with the SC. For migration, that is the tested-VM record. For maintenance, it is the migration record. [Size-limit recovery](docs/NATIVE_HOST_MAINTENANCE.md#reopen-after-an-overnight-break-or-a-size-warning)

## Notebook checks and validation

Both practice paths were exercised from a clean clone in VS Code. Fresh project kernels reopened saved records. Next-day exercises renewed expired migration evidence for each topology and continued into the appropriate maintenance plan. A one-byte-over-limit save was rejected and a fresh kernel reopened the last successful JSON with its original history. These checks used synthetic OLVM observations. Site qualification and a live deployment pilot remain open. [Project scope and deferred deliverables](docs/PROJECT_BRIEF.md) · [Sources and qualifications](docs/SOURCES.md)

From the project root with the notebook environment active, run the offline tests with this command.

```bash
python -m unittest discover -s tests -v
```
