# OLVM PoC Assistant

Guide customers through native Oracle Linux Virtualization Manager (OLVM) installation, verification, and troubleshooting, then provide reusable deployment aids and a record of what was learned. The administrator performs the guided actions. AI access and a Codex plugin are not required dependencies for using the resulting native procedures and scripts.

**Status — 18 November 2026:** the notebook now implements Checkpoint A, the guided readiness review before native software preparation, for both deployment choices. It includes grouped checks, separate host/storage evidence, progress and blockers, local save/reopen, and HTML export. Offline tests and the native VS Code synthetic walkthrough passed; the implementation was accepted. The first full runbook is outlined; no installation or live-deployment validation is included.

## Start here

- [Project brief](docs/PROJECT_BRIEF.md): decisions, boundaries, proposed first runbook, and remaining scope choices.
- [Sources and gaps](docs/SOURCES.md): reusable references, evidence limits, and work needed before writing an executable procedure.
- [Readiness design](docs/READINESS_DESIGN.md) and [checklist](docs/READINESS_CHECKLIST.md): approved per-role checks, notebook flow, evidence states and source qualifications for both topologies.
- [Native preparation walkthrough](docs/NATIVE_PREPARATION.md) and [Checkpoint B design](docs/CHECKPOINT_B_DESIGN.md): approved preparation guidance and stage/evidence design; implementation and target validation remain future work.
- [Getting started with Jupyter in VS Code](docs/GETTING_STARTED_JUPYTER.md): short installation and access guide.
- [Representative notebook](notebooks/olvm_poc_representative.ipynb): open locally and run the interactive example with synthetic data.

The approved general-installation scope covers **self-hosted engine (SHE) plus standalone Manager**, with distinct installation paths. PoC success includes an Engine and two KVM hosts, shared data storage, VM networking, Oracle Linux template import, VM creation, live migration, and a planned host-maintenance cycle; see the [success criteria](docs/PROJECT_BRIEF.md#approved-poc-success-criteria). Completion also requires a customer prerequisite-check script for future deployments, documentation of issues and troubleshooting addressed, and an installation script derived from the assistant session's inputs and outputs. See the [required handoff deliverables](docs/PROJECT_BRIEF.md#required-completion-deliverables). Script delivery is required; subsequent execution is customer-controlled.

The experience is interactive. It introduces OLVM, PoC coverage, and success criteria, then asks the administrator to choose **three-node standalone Manager (preferred/default)** or **two-node SHE** before showing the matching architecture diagram. See the [opening experience](docs/PROJECT_BRIEF.md#interactive-opening-experience). The notebook implements this opening and Checkpoint A; the complete installation runbook remains future work.

The preferred presentation format is a **Jupyter notebook opened by the customer in VS Code using Microsoft's Jupyter extension**. Customers launch it themselves; the SC remains a coach and support facilitator. The getting-started guide covers installation and access only. Windows-specific setup and Windows-administrator onboarding are outside the current focus.

The starting nodes already have **Oracle Linux 9 or 8 Minimal Install**, with hostnames, IP addresses, DNS, and time synchronization configured. Shared storage is expected to be provisioned and presented to the intended hosts beforehand; storage-domain creation remains part of the PoC. The assistant guides the administrator through readiness checks and interprets the results they provide. Exact release and kernel eligibility must be verified for the chosen roles before deployment.

The working release order is **general OLVM installation first**, followed by a **host boot-from-SAN extension**. Broader migration, routine administration, and disaster recovery belong in separate related runbooks.

Each installation step should explain its purpose, prerequisites, operator decisions, native action, expected observations, verification, and safe stopping/recovery boundaries. A successful command or healthy status alone is not acceptance evidence.

## Records and sharing

Keep populated worksheets, credentials, environment inventories, logs, native answer files, and customer correspondence in approved operational storage outside this project. References here describe reusable material; they do not authorize publication or reuse of customer records.

The conservative `.gitignore` allows only explicitly listed reusable documentation, notebook, helper, dependency, and test files. Prototype session JSON and HTML exports under `notebooks/.poc-sessions/` remain ignored. Notebook saves can embed widget state: clear outputs and review notebook metadata before sharing. Keep local coordination instructions and customer source material excluded, and review the actual content and destination before publication.

## Prototype checks

From the project root, with the notebook environment activated, run `python -m unittest discover -s tests -v`. These offline checks use synthetic data and do not contact OLVM hosts. The notebook launches [readiness_ui.py](notebooks/readiness_ui.py), backed by the evidence model in [readiness_model.py](notebooks/readiness_model.py) and guidance in [readiness_catalog.py](notebooks/readiness_catalog.py). The original [poc_workbook.py](notebooks/poc_workbook.py) retains its helper API and legacy-record support.

Use the **Plan**, **Checks**, and **Review and files** tabs in order. Record each observation with its actual observation time, origin, reviewer and rationale within a named verification cycle. Save or export after recording or explicitly discarding unfinished edits. Changes and reopened records invalidate previous readiness; a reopened record requires a new cycle and fresh observations. Legacy single-check records open only as historical previews. Complete synthetic examples remain prominently labeled **Practice only**; mixed provenance cannot establish real readiness. P01–P04 are displayed as **Not due yet**, including separate later storage access checks per host and resource.

The expanded Checkpoint A workflow has 35 passing offline tests covering both topologies, evidence/state rules, import validation and widget transitions. On 18 November 2026, its native VS Code walkthrough verified both diagrams and role inventories, grouped evidence entry, failed and missing checks, immediate invalidation after topology and planned FQDN changes, and save/restart/reopen stale handling. Complete synthetic examples showed 47/47 standalone and 46/46 SHE observations passing while remaining **Practice only — would be ready for native preparation**. The exported HTML summary, diagram and expanded evidence were visually reviewed in VS Code's integrated browser. The walkthrough reused the isolated macOS arm64 environment with VS Code 1.147.0, Python 3.13.7 and `ipywidgets` 8.1.9. No host observations or deployment actions were performed; these results validate only this local synthetic notebook experience.

On 17 November 2026, a synthetic walkthrough in native VS Code verified both architecture choices, evidence interpretation and invalidation, save/reopen across a kernel restart, and HTML export. The exported record was visually reviewed in VS Code's integrated browser. The tested environment was macOS arm64, VS Code 1.146.0, Python 3.13.7 in a fresh `.venv`, Microsoft Python 2026.10.0 and Jupyter 2025.9.1, `ipykernel` 7.4.0, and `ipywidgets` 8.1.9. This verifies the local prototype experience only; it does not establish live OLVM readiness or compatibility across other environments.
