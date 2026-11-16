# OLVM PoC Assistant

Help customers understand, perform, verify, and recover from native Oracle Linux Virtualization Manager (OLVM) installation steps. Customer-controlled automation may later assist with selected steps; AI access and a Codex plugin are not required deployment dependencies.

**Status — 16 November 2026:** scope and success criteria under review. The first runbook is outlined, not yet a verified installation procedure. No executable implementation or live-installation validation is included.

## Start here

- [Project brief](docs/PROJECT_BRIEF.md): decisions, boundaries, proposed first runbook, and remaining scope choices.
- [Sources and gaps](docs/SOURCES.md): reusable references, evidence limits, and work needed before writing an executable procedure.

The approved general-installation scope covers **self-hosted engine (SHE) plus standalone Manager**, with distinct installation paths. PoC success includes an Engine and two KVM hosts, shared data storage, VM networking, Oracle Linux template import, VM creation, live migration, and a planned host-maintenance cycle; see the [success criteria](docs/PROJECT_BRIEF.md#approved-poc-success-criteria).

The planned experience is interactive. It introduces OLVM, PoC coverage, and success criteria, then asks the administrator to choose **three-node standalone Manager (preferred/default)** or **two-node SHE** before showing the matching architecture diagram. See the [opening experience](docs/PROJECT_BRIEF.md#interactive-opening-experience). No interface has been implemented yet.

The working release order is **general OLVM installation first**, followed by a **host boot-from-SAN extension**. Broader migration, routine administration, and disaster recovery belong in separate related runbooks.

Each installation step should explain its purpose, prerequisites, operator decisions, native action, expected observations, verification, and safe stopping/recovery boundaries. A successful command or healthy status alone is not acceptance evidence.

## Records and sharing

Keep populated worksheets, credentials, environment inventories, logs, native answer files, and customer correspondence in approved operational storage outside this project. References here describe reusable material; they do not authorize publication or reuse of customer records.

The conservative `.gitignore` allows only these three documentation files and itself into source control. Keep local coordination instructions excluded, and review the actual content and destination before publication.
