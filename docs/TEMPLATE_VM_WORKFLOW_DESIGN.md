# Template and test VM notebook design

21 November 2026 · Approved design; implemented and locally validated with synthetic evidence · Continues accepted schema 5

This design accompanies the [native walkthrough](NATIVE_TEMPLATE_VM.md). It defines
a **Template and test VM** segment after Storage and networks for both standalone
Manager and SHE. Its implementation extends the notebook while preserving schemas 1–5 and their accepted runtime.
The administrator performs native actions; the SC coaches. This design was approved
on 20 November 2026. Implementation, local synthetic testing, native notebook acceptance and live acceptance
remain distinct steps.

## Outcome and interaction

Show the selected topology, Engine/DC/cluster, both hosts, VM-data domain/network,
and separate SHE Engine VM/storage. Carry current upstream choices forward. Ask
only for missing intent and exact source/build qualifications. Display a persistent
status explaining whether the record is administrator-supplied or **Practice only**.

Use five stages: **Qualify artifact → Register template → Create VM → Boot and check
guest → Review**. Each shows why the step matters, the selected plan, prerequisites,
native instructions, expected observations, current results and retained history.
The administrator can inspect historical facts even when a current action is gated.
The original evidence panel must be separate from the blank new-observation editor.

The bounded outcome is one intended registered Oracle Linux template/version and
one new VM created from it, currently booted with verified supplied storage/network
observations. A preexisting template may be inspected without inventing an import;
an existing appliance VM cannot silently replace the new-VM criterion. Full PoC
success remains pending migration, peer-host guest checks, planned maintenance,
required scripts/troubleshooting handoff and separately authorized live acceptance.

### Three-node standalone walkthrough

The standalone notebook pairs TV01–TV10 with the operator’s portal or shell steps, the observed output, and the destination field. A prospective import review covers the staged archive and route/resource readings through the actual start. A later report of a mismatch collected within that interval holds the original import. A correction collected after import cannot qualify its start. Before an unstarted import, fresh corrected readings and a new review can qualify the corrected archive.

In standalone rules revision 2 a service probe requires at least one successful response and successes cannot exceed attempts. The selected route must cover the actual IP or a configured-path DNS answer in the endpoint’s address family. An unavailable TV09 or TV10 has an explicit planned `obligation_id`, so recording the missing reading supersedes only that question or endpoint. A legacy unavailable row without scope leaves each applicable obligation due until rechecked.

The schema number remains 6. New standalone journals use `olvm-template-vm-standalone-2`. Readers replay original journals using their recorded rules. Opening an older standalone journal preserves its existing events and rechecks current eligibility under the revised rules. Its next saved revision records the length of its legacy prefix in `legacy_events` and validates subsequent events under revision 2. Previously saved migration records replay their embedded seed under the rules in effect when it was accepted. A new migration continuation requires the current assessment.

### Two-host SHE with NFS VM-data

A new schema 6 continuation from the guided SHE NFS record uses the SHE evidence revision. TV03 records the imported template’s VM network and vNIC profile IDs. Each endpoint observation includes independent post-probe host and HA readbacks. Both physical hosts must be Up, report one healthy Manager on the same owner and identify the intended Engine domain. The test guest’s actual host is bound separately at startup. The SHE continuation shares the scoped DNS, endpoint and import-review rules with the standalone walkthrough.

Storage reconciliation records the newly appended storage events and digests of the prior and resulting storage records. Replay rebuilds the full validated storage record from the retained seed and the ordered additions. The existing byte and aggregate bounds still apply. Earlier record revisions keep their original evidence contract.

## Plan and value contracts

These are project contracts, not Oracle product requirements. The approved bounded defaults are:
one Oracle OLVM OVA, one contained appliance, one boot disk, one tested filesystem, one NIC and a small
filesystem probe. This revision stops on extra disks/NICs or a filesystem spanning
multiple virtual disks until a per-object variation is separately designed. Artifact/build, clone mode, firmware and sizing require an explicit
qualified decision. Unknown suitability blocks its affected action.

All objects below have **exact listed keys**; unknown/missing keys, wrong primitive
types, duplicate keys and invalid enums reject import. A required but uncollected
value is represented by an explicit observation outcome, not a fabricated default.
`null` is allowed only where declared. Booleans are not integers. Strings contain
no NUL/control characters other than permitted text newlines; no secrets or embedded
native answer files are accepted. Free text is always escaped on display/export.

| Type | Exact contract |
| --- | --- |
| `ID` / `Ref` | Nonempty bounded identifier, at most 100 characters. `Ref` is `{owner, id}` for a record/event of the required type; no name-based lookup. Native IDs are separately typed strings, not journal references. |
| `Time` | Explicit timezone ISO-8601 instant, normalized for comparison; finite and parseable; actual/creation/supply times cannot be future relative to one fixed validation instant. Explicit cycle/receipt expiry may be future and is validated against its horizon instead. Preserve original stored text. |
| `Text` / `Evidence` | Nonempty text up to 2,000 characters; evidence is 1–20 sanitized opaque references of at most 500 characters each, with no embedded log payload. |
| `Digest` | Lowercase 64 hexadecimal characters, SHA-256 only in this revision. A native ID need not look like a UUID but must fit `ID`. |
| `Context` | `{engine_id, dc_id, cluster_id, host_ids, data_domain_id, backing_id, network_id, vnic_profile_id, she_engine_vm_id, she_domain_id}`; two distinct host IDs, all other IDs nonempty except SHE fields null for standalone; SHE fields required and distinct from test resources. Values agree with the current qualified schema5 projection. |
| `Artifact` | `{publisher_url, readme_url, filename, build, architecture, format, guest_release, expected_sha256, expected_bytes, staging_host_id, staging_path, route, qualification_ref}`. HTTPS source URLs, x86_64/ova/direct-template-import enums; positive exact byte count or null when publisher does not specify; absolute path; one of the intended hosts; source qualification reference. Other architectures/formats/routes need a future contract, not a relabel. |
| `Sizing` | `{vcpu, memory_bytes, firmware, boot_order, clone_mode, disk_interface, disk_profile_id}`; positive integers, firmware bios/uefi, boot_order exactly `[disk]` in this bounded path, clone_mode thin/clone as qualified on installed build, interface/profile nonempty qualified strings. vCPU<=1024 and bytes<=2^53-1 are parser caps, not support limits. |
| `Comparison` | Exactly `{expected, observed, result, reviewer, rationale, evidence_refs}`; expected/observed bounded nonsecret text, result match/mismatch/unverified, other fields required. Used only for explicitly identified source/operator judgments; a match is a supplied reviewed comparison, never independently inferred from prose. |
| `GuestIntent` | `{hostname, initialization, auth_method, addressing, dns_servers, dns_questions, endpoints, test_directory, probe_bytes, expected_initialization_status, agent_policy, expected_agent_status, mtu, route_policy}`. Initialization cloud-init/qualified-image-default; auth_method password/key reference label only, no credential; addressing dhcp/static with intended CIDRs or approved DHCP constraints; DNS 1–4 server IPs, questions 1–4; endpoints 1–4; absolute directory; probe_bytes integer 1–4096; expected_initialization_status nonempty qualified label, agent_policy required/optional, expected_agent_status nonempty or null only for optional, mtu integer576–9000, route_policy nonempty qualified intended-path description reviewed using Comparison. |
| `DNSQuestion` | `{id, name, type, expected_answers}`; type A/AAAA; 1–8 canonical address answers, all same family; no wildcard expected-pass answer. |
| `Endpoint` | `{id, name, destination, family, method, port, expected, required}`; family ipv4/ipv6, method icmp/qualified-service, required true in this revision, ICMP port null or service port integer1–65535; expected nonempty description, qualification reference required for a service method. Address/hostname syntax validated. |
| `Plan` | `{context, artifact, sizing, guest, import_request_id, vm_request_id, template_name, template_version_policy, vm_name, expected_disks, expected_nics, qualification_refs, reviewer, rationale}`; expected_disks and expected_nics are exactly integer1 in this revision. Names are labels, request IDs unique within this deployment lineage; qualification_refs are earlier TV02/source-decision references or explicit cited source-decision strings for the initial plan. reviewer/rationale nonempty. |
| `Binding` | `{template_id, template_version, vm_id, boot_id, host_id, disks, nics}`. Nullable only before the object exists; disks array0–1 of `{disk_id, domain_id, interface, serial, virtual_bytes}`, nics array0–1 of `{nic_id, mac, profile_id, network_id}`. IDs unique per collection; serial may be null pending qualified mapping; virtual_bytes positive integer; canonical MAC. A nonnull current host must be one of the two intended hosts. |

For `GuestIntent.addressing`, use exactly `{mode, cidrs, dhcp_constraints}`: static
requires 1–8 syntactically valid CIDRs and null constraints; dhcp requires an empty
CIDR list and constraints exactly `{allowed_cidrs, reserved_ip}`: 1–8 validated
CIDRs and an IP or null. Every observed routable address must lie in an approved
range and equal the reservation when specified. Static routable addresses must
match the intended CIDR set. Retained link-local addresses alone cannot pass either
mode or an endpoint check. One addressing policy applies to the single intended NIC.
DNS names/hostnames have validated syntax and maximum253 characters, source URLs
maximum1,000 and paths maximum500. Qualified variations outside these bounded
types stop for design/route qualification; they are not silently truncated.

The `Endpoint` service qualification is carried in `expected` as a cited approved
method/evidence reference, not an executable command. Initial `qualification_refs`
in a Plan are source-decision strings only; later plan revisions may also refer to
prior TV02 observations using `Ref`. Neither form itself establishes a passing check.

## Check matrix and observations

Every observation payload has exactly `{check, subject, plan_ref, cycle_ref,
binding_ref, upstream_refs, prerequisite_refs, observed_at, method, reviewer, rationale, outcome,
values, evidence_refs}`. `subject` is a typed `Ref` to an already retained assignment,
binding or action, or `{owner, id}` identifying the current schema6 record for TV01/02.
`binding_ref` is null only before resource binding; other refs resolve to earlier
retained events of the required owner/type and exact resource. `upstream_refs` names
the actual prior E/SN/P04 observations used, never a later event or string label.
`prerequisite_refs` are exact earlier TV observations/actions/action-progress reports from this schema6
owner: TV03→TV01/02 and import or inspection; TV04→TV03 and creation; TV05→TV04
and start; TV06/08→TV05; TV07→TV06 and file-probe; TV09→TV08; TV10→TV08 and
connectivity-probe, plus TV09 for a named destination. TV01/02 may use an empty
list. Current observation dependencies require compatible relevant plan fields,
current generations and the exact VM/boot/disk/NIC or question/endpoint. Historical
import/creation/start references instead retain their original plan and pre-action
binding, which may not yet contain the newly returned object or boot. Link those
through the original intended request, actual returned identity and timed effects;
check semantic compatibility with the current intended artifact/template/VM.
An unrelated DNS-plan change must not demand a fabricated second VM creation.
Stale or mismatched current facts remain failed/unqualified, never rebound to the
latest row during replay. Historical valid-at-start facts remain visible separately.
An action dependency identifies the original action and its latest report available
at this observation's sequence (the action itself if no progress report exists).
The [action eligibility rules](#action-eligibility-and-current-history-blockers)
apply in addition to identity matching. A later completion report cannot promote
an earlier observation that referenced an incomplete or unqualified operation;
record a new observation event against the completed report, preserving its actual
collection time and enforcing the current cycle/effect-time requirements.
`outcome` is observed/failed/unavailable; values may be null only for unavailable
with reason/evidence. `event.at` is supply time; `observed_at` is actual collection
time. Derive PASS/FAIL/MISSING/STALE/UNQUALIFIED from typed facts and dependencies;
an operator cannot set PASS directly. The common reviewer/rationale explains the
comparison. Methods are portal, host-cli, guest-cli, console, dns-query or
qualified-service, restricted per row.

All `values` shapes below are exact. Observed native object arrays allow0–20
entries, including duplicate native IDs so an anomalous result remains recordable;
assessment compares count/uniqueness against the single-disk/NIC plan and fails
mismatches. Only qualified Binding arrays enforce unique IDs and expected counts.
Duplicate journal IDs/keys remain structural errors. Out-of-bound observed lists
retain an unavailable observation and sanitized external evidence, never a partial
list presented as complete. Booleans are observed facts, not substitutes for required identity evidence.
`status` fields use the selected source-qualified expected label recorded in TV02;
unknown/contradictory labels fail or remain unqualified.

| Check | Exact values and required binding | Pass boundary |
| --- | --- | --- |
| TV01 Artifact bytes | `{filename, build, architecture, format, actual_bytes, expected_digest, observed_digest, staging_host_id, staging_path, readable, evidence_manifest}`; artifact plan, host-cli and source evidence. | Intended OVA/build/host/path, positive bytes matching expected when specified, complete equal SHA-256, readable and trusted manifest. One appliance/VM is confirmed in TV02. |
| TV02 Route and resources | `{engine_build, host_builds, guest_compatibility, route, contained_vms, availability_label, stopped_label, running_label, capacity, access, qualification_refs}`; portal/host-cli with exact Context. host_builds two `{host_id, build}`; guest_compatibility/access use Comparison; capacity described below. | Exact route/build/artifact/guest/firmware qualification, contained_vms=1, no unresolved source conflict, current capacity/access/management/SHE duties. Unknown stops. |
| TV03 Registered template | `{template_id, version, status, artifact_digest, disks, pending_jobs, errors}`; portal, import action/latest-report refs or explicit existing-inspection ref. disks use Binding disk shape. Counts integers>=0. | Eligible completed import, or eligible independently existing-template inspection under the explicit route below; actual registered intended template/version/artifact, expected disk/domain/profile mapping and final usable status, zero relevant pending jobs/errors. Disk profile/settings captured in evidence against Plan sizing. A VM-only result fails. |
| TV04 Created test VM | `{vm_id, template_id, template_version, creation_action_ref, creation_status, current_status, sizing, disks, nics, ancestry_method}`; portal, prior new-VM action and binding. | Distinct new VM ID, qualified creation evidence from intended template/version, original stopped/created status at creation, current domain/NIC/profile/boot choices and counts. Current status may be qualified stopped before start or running afterwards; the historical creation fact is separate. Existing VM inspection alone cannot satisfy creation. |
| TV05 Boot and identity | `{vm_id, host_id, boot_id, portal_state, console_usable, login_usable, hostname, os_release, architecture, kernel, initialization_status, agent_status}`; console/guest-cli with prior start action/latest-report refs. | Eligible completed start, qualified at actual start, for this VM/boot; intended current VM/host/boot, Oracle Linux release/architecture, usable login, initialization_status equals the qualified expected label and identity matches. agent_status equals the required expected label, or may be unavailable only if agent_policy is optional; Up or matching guest facts cannot qualify an unreviewed/expired start. |
| TV06 Guest disk mapping | `{disk_id, domain_id, device, serial, mapping_method, filesystem_uuid, mount, filesystem_type, mount_options, available_bytes}`; guest-cli+portal refs, one row per intended filesystem/disk. serial may be null only with a qualified alternative evidence method. | Unambiguous VM disk/domain→device→filesystem/mount mapping; intended writable filesystem and capacity. UUID or size alone is insufficient. Additional unexamined disks stay missing. |
| TV07 Small I/O | `{disk_id, filesystem_uuid, directory, file_path, byte_count, expected_digest, observed_digest, write_ok, read_ok, started_at, ended_at}`; guest-cli, prior file-probe action/latest-report/binding and TV06. | Eligible completed file probe, qualified at its actual start; approved new-file location, 1–4096 intended bytes, successful write/read and matching expected digest in the same current boot/mapping. Matching bytes cannot qualify an unreviewed/expired probe. Does not assert durability/performance. |
| TV08 Guest NIC and route | `{nic_id, mac, interface, profile_id, network_id, addresses, mtu, routes, dns_servers, route_comparison}`; guest-cli+portal refs, one row per NIC. routes0–16 `{destination, gateway, interface, table, family}`, gateway null only for on-link. | Actual NIC/MAC/profile/network, expected address/range/prefix, MTU and applicable routes/resolvers match qualified intent; source/interface routing for endpoints retained. route_comparison uses Comparison against the planned route_policy; a passing reviewed comparison is labeled supplied, not algorithmic traffic proof. |
| TV09 DNS | `{question_id, resolver, response_status, answers, configured_path_used}`; dns-query with TV08. answers0–8 valid IPs. | Expected question/type/resolver and answer, successful response; actual query through the configured guest resolver path with configured_path_used=true, matching an intended resolver; not only hosts/NSS. An explicit-server-only diagnostic is retained but cannot alone pass TV09. |
| TV10 Endpoint | `{endpoint_id, destination, source_address, interface, route, method, port, attempts, successes, response, comparison, started_at, ended_at}`; guest-cli or qualified-service with prior connectivity-probe action/latest-report and TV08/09 where name used. route has same shape as TV08. | Eligible completed connectivity probe, qualified at actual start, for this endpoint/method/VM/boot; matching traffic cannot qualify an unreviewed/expired probe. Expected response and route/interface match; destination is neither loopback nor any local guest address, and egress uses the intended NIC. comparison is Comparison against the Endpoint expected criterion; service acceptance is explicitly supplied reviewed evidence; ICMP requires bounded attempts1–3 all successful unless a different explicit criterion is qualified in plan. Service criteria fixed before probe. No Internet default. |
| TV11 Segment review | Derived only; never a supplied observation/event kind. | All required TV01–TV10 current and passing with eligible required import/inspection, new-VM creation, start and probe operations; no derived action-history blocker, blocking issue or unresolved partial/unknown effect; both upstream host obligations current. History blockers apply even without an issue event. Only the explicit fresh-probe recovery below can clear its prior probe blocker without changing historical qualification. Administrator-supplied result is labeled supplied, not independently live-verified. Synthetic/mixed always Practice only. |

TV02 `capacity` is exactly `{staging_available_bytes, staging_required_bytes,
domain_available_bytes, domain_required_bytes, host_available_memory_bytes,
host_required_memory_bytes, cpu_policy, she_reserve_qualified}`: byte values are
nonnegative integers<=2^53-1, with positive requirements. Insufficient availability
is valid failure evidence: available>=required is a PASS comparison, not a parser
constraint;
memory maps have exactly both host IDs; cpu_policy is Comparison against the qualified CPU/reservation decision, she_reserve_qualified is true only for qualified SHE or null for
standalone. Capture source/measurement time, thin-growth policy and reservations in
evidence. This is a bounded supplied capacity comparison, not a scheduler guarantee.

Current observation keys are `(check, subject owner/id, plan generation, binding
generation, cycle)`, additionally question_id for TV09 and endpoint_id for TV10.
TV06/07 refer to the one intended disk/filesystem and TV08 to the one intended NIC;
extra objects are failed observed facts, not silently omitted obligations. For a
key, the last supplied observation is current only if its collection time and
dependencies are current; it cannot erase an unresolved failure/issue merely by
being later. Collection time must be nondecreasing within the same key; an older
late-supplied observation is retained as history only. Manual Comparison results
are visibly distinguished from deterministic ID/digest/count/time comparisons.

## Native actions and receipts

Supported action enums in this revision are `import-template`, `create-test-vm`,
`start-test-vm`, `guest-file-probe`, `guest-connectivity-probe`, and `inspect-existing`.
No delete, cleanup, reimport, template sealing, conversion, maintenance or migration
action is implicitly supported. Read-only existing inspection can establish facts
but cannot fabricate a missing native creation/start or change the outcome criterion.

| Action review | Required current evidence before action | Future result deliberately excluded |
| --- | --- | --- |
| Import template | Current upstream Context, TV01/02, unused import request, qualified capacity/access. | TV03. |
| Create test VM | Current upstream, TV01–03, unused VM request and current sizing/initialization/capacity decision. | VM existence/TV04. |
| Start test VM | Current upstream, TV02–04, qualified boot/initialization and stopped/eligible state. | Guest boot/TV05. |
| Guest file probe | Current upstream/VM/boot, TV05/06, designated writable new-file location and capacity. | TV07. |
| Guest connectivity probe | Current upstream/VM/boot, TV05/08, qualified endpoint/method; current TV09 if name-dependent. | TV10. |
| Inspect existing | Exact target identity, access and source-qualified read-only method; for an independently existing template, current upstream Context and TV01/02 are also required. Label as inspection. | No fabricated native import, creation or start; no retrospective repair of a known unqualified import. |

The review event freezes its plan/binding/cycle, prior prerequisite refs, dependency
generation vector and qualification at review time. A receipt cannot cite its own
future action/observation. Actual action payload records `{action, receipt_ref, plan_ref, binding_ref, scope,
request_id, started_at, ended_at, outcome, effects, returned, details, evidence_refs}`.
Outcome is succeeded/partial/failed/unknown; receipt_ref may be null for unreviewed
historical actions, which remain unqualified. plan_ref is an explicit earlier
historical plan; binding_ref is an earlier binding or null exactly when the target
had no binding yet. Neither is inferred from the current plan at report time. A
receipt, when present, must have those same original refs. ended_at may be null only for unknown
or still-partial work. returned is `{template_id, template_version, vm_id, disk_ids,
nic_ids, task_ids, file_paths}` with null scalar IDs/empty arrays when unknown,
each array<=20. effects is an array1–20 of exact `{kind, observed_at, object_ids, evidence_refs}`
objects: observed_at is Time or null only for unknown, object_ids is0–20 bounded
native IDs (wrong/duplicate actual IDs retained), evidence_refs uses Evidence. Kind is one of `none-observed`, `transfer-started`,
`template-created`, `vm-created`, `vm-started`, `file-created`, `probe-performed`,
`inspection-only`, `unknown`; none-observed/unknown cannot be mixed with
positive effects. Positive effects require observed_at between action start and
supply, and a returned native identity or explicit missing-ID issue. Effect
observation time is a bound on what was known, not an invented exact completion
time. Postchecks must be collected at or after the cited effect observation;
unknown effects cannot qualify a success. A partial action may have no end time
while retaining timed observed effects. Contradictory outcome/effects are retained as unqualified issues,
not coerced into successful state. Structural type errors still reject import.

Both the review and original action retain the same exact typed `scope`, frozen
with their original plan and pre-action binding. Its `kind` equals the action enum;
the remaining exact keys are:

| Scope kind | Remaining exact keys and comparison |
| --- | --- |
| `import-template` | `{import_request_id}` equals the plan's import request; artifact/target are frozen by plan_ref. |
| `create-test-vm` | `{vm_request_id, template_id, template_version}` equals the plan's request and prior qualified template binding. |
| `start-test-vm` | `{vm_id}` equals the intended VM; boot identity is a later effect/postcheck, not a future review prerequisite. |
| `guest-file-probe` | `{vm_id, boot_id, disk_id, filesystem_uuid, test_directory, probe_bytes}` equals the qualified current TV05/06 and guest plan. TV07 must match this scope and the actual new file artifact. |
| `guest-connectivity-probe` | `{vm_id, boot_id, nic_id, endpoint_id}` selects exactly one Endpoint.id in the frozen plan, including its destination/method/port/expected criterion. TV10 must match that endpoint and actual bound path; a probe for another endpoint cannot substitute. |
| `inspect-existing` | `{object_kind, object_id}`; object_kind template/vm/disk/nic, native object ID and source-qualified read-only method are explicit. Only the defined independently existing-template route can establish TV03; other inspections are diagnostic. |

IDs, paths and byte counts use the existing bounded types. When receipt_ref is
null, retain the supplied historical scope but mark the action unqualified; no
current plan or later observation may supply a missing earlier authorization.

Preserve actual IDs even when wrong: an unintended template/domain/VM is a failed
native result, not a parser exception or automatic adoption. Binding adoption is a
separate explicit event, checks actual versus intended identity and invalidates
dependent evidence. A qualified creation result must match its original template
and request; later changes cannot rewrite ancestry.

Any observed template/VM creation consumes the intended request and reserves actual
returned identities, even on failed/partial/unqualified outcomes. Also retain a
possible-effect hold when outcome/effects are unknown or a transfer is unresolved.
Do not unblock by changing a name/request ID: resolve current residual state and
the source-qualified next step first. Legitimate new assignments require a new
plan/request with distinct purpose/identities, explicit reviewer justification and
resolved prior intent; this is not an automatic retry mechanism. This revision has
no general recovery mutation route. Failure evidence/inspection can be recorded;
an unsupported required recovery action stops for separate qualification/design.

## Same-operation progress and completion

An `action` event starts one recorded native operation, even if its first report
arrives after execution. Additional `action-progress` events report that **same**
operation; they are not retries, new native actions or correction attempts. Their
exact payload is `{action_ref, previous_report_ref, outcome, ended_at, effects,
returned, operation_match, details, evidence_refs}`. `action_ref` is the earlier
original action; `previous_report_ref` is its latest prior report (initially that
action, subsequently the preceding progress event). Outcome, end, effects and
returned shapes are the same as the action payload. `operation_match` is Comparison
with source evidence tying the native task/results to the original operation.
All common event origin, chronology, owner/reference and finite/bounded value rules
apply. Invalid/forward/wrong-owner report references reject structurally.

The original action kind, receipt, request, plan, pre-action binding, scope and start time
are immutable and absent from the progress payload. Preserve all previous reports
and effects. Every progress link, including terminal corroboration, requires
operation_match.result=match with supporting attribution evidence before it can
advance the trusted projection or contribute to eligibility. Mismatch/unverified
comparisons remain retained as derived blockers even when task IDs appear equal;
they cannot clear a hold or silently establish success. Their resolution requires
separate qualification, not a later report that simply skips the failed comparison.
Reports carry cumulative known returned IDs and positive observed effects;
previously known task/object IDs and end time cannot be removed or replaced.
Unknown IDs may become known only with same-operation evidence. If no native task
ID was initially available, a matching supplied operation comparison must establish
the original request/start/target and later task/result association; it cannot
override a contradictory known ID. Wrong task/identity/end or regressed effects
remain retained conflicting native reports and create a derived blocker; they
never update the trusted current operation projection or silently rebind intent.

Report supply times follow journal order. Actual end must be at/after original
start and no later than its report's supply time; new effect observations are
bounded by start/supply and ordered after prior knowledge of those effects. A late
report may reveal that completion occurred before the previous report was supplied;
retain that actual end and the earlier observer's uncertainty without inventing
a new execution. Future actual end/effect times reject. Source observations may
be supplied late, but new acceptance still needs a later observation event referring
to the now-available completion report and current freshness/binding checks.

`partial` with null end is ongoing; `unknown` retains a hold until conclusive
same-operation evidence is supplied (any already known end stays fixed).
`succeeded`, `failed`, or `partial` with known end is terminal. Terminal success
requires a known end and action-appropriate observed effects/identities. An identical
terminal repeat is retained as corroboration only, with no new execution, effect,
generation or intent consumption. A conflicting terminal report or terminal-to-
ongoing regression creates a blocker and requires separately qualified resolution;
it cannot overwrite a terminal failure with success. Ordinary terminal failure or
partial completion remains blocking, with all effects retained.

Earlier `unknown` or `none-observed` effect markers describe what was known then;
keep them in their original reports, but a later matched report may replace those
markers with newly evidenced positive effects in the current projection. The
single-report prohibition on mixing those markers with positive effects remains.
Actual positive effects/IDs already observed can never be removed as though they
were uncertainty markers.

An eligible same-operation final success clears only that operation's ongoing/
unknown hold. It does not create a valid missing receipt, clear an identity conflict,
supply TV postchecks or consume creation intent a second time. A succeeded final
report with unqualified original start remains an unqualified operation. Normal
qualified import progress from task T to completion of T with template U therefore
needs no second import, correction event or fictitious recovery action.

## Action eligibility and current history blockers

Derive `eligible(operation, report_sequence)` from the original action and the
nonconflicting report chain available at that sequence; never trust a stored
qualified flag. Eligibility requires a terminal succeeded outcome with known end,
the required actual effects and intended identities, a correctly bound pre-action
receipt and prerequisites valid at actual start, and no relevant effective-before/
equal-start or unknown-time invalidation. Require receipt.at<=start<receipt.expiry.
Every accepted progress link must have a matching operation comparison and stable
scope; original action.scope must equal receipt.scope, and observation scope must
match the cited operation's exact obligation (including Endpoint.id for TV10).
Recompute after new upstream knowledge; later matching facts or current plan
changes cannot retrospectively manufacture valid-at-start qualification. Preserve
valid-at-start late reports separately from stale current evidence.

TV03 requires an eligible import or eligible independently existing-template
inspection; TV04 requires eligible new-VM creation; TV05, TV07 and every TV10
require eligible start, file probe and matching endpoint probe respectively.
Presence of an action/reference, successful actual result or passing Comparison
alone is insufficient. An otherwise matching row with an unqualified required
operation is UNQUALIFIED, and TV11 cannot pass. Its dependent rows remain gated
until their prerequisites qualify, while all actual supplied facts remain visible.

TV11 and new action reviews also derive blockers over **all retained operations in
this schema6 lineage**, independently of explicit issues: non-successful, incomplete,
unknown, conflicting or unqualified required operations block unless the exact
fresh-probe recovery below applies. Evaluate one operation per original action,
not every progress report as a separate unfinished execution. Changing names,
plans, cycle, request IDs or selecting a different report cannot hide that history.
Identical terminal corroboration is not a blocker. Material new reports/late
invalidations stale or disqualify affected current dependencies; harmless identical
reports do not invalidate an otherwise current successful check.

The existing-template inspection route is available for an independently existing
template with qualified TV01/02, exact template/version/artifact/domain identities,
an eligible read-only inspection and fresh TV03. It does not claim an import was
performed. It cannot erase a known unqualified/incomplete import in this lineage,
and it never replaces the separate new-VM creation or qualified start requirements.
This revision offers no independent current-state recovery for unqualified import,
creation or start, nor for conflicting identity/terminal reports; those remain
explicit stops for a separately qualified recovery design. No shutdown/restart,
reimport, deletion or retrospective receipt is prescribed to clear them.

For a prior file/connectivity probe only, the already described fresh-probe path
may establish new current acceptance while retaining the original qualification:

1. The old probe has a known end and no unresolved operation-identity/terminal
   conflict. Preserve its actual effects; a still-running/unknown probe cannot
   be retried. Create a blocking issue whose subject_ref is that original action.
2. A new review sets `recovery_of` to that original action and uses a new probe
   request ID. Only its specific prior probe-history blocker and matching issue
   are exempted from this review gate; every other blocker and current prerequisite
   still applies. VM/boot and intended disk/filesystem or NIC/endpoint/method must
   be qualified. File probes use a distinct new private directory/file and current
   capacity/access; they cannot reuse or erase the earlier artifact.
3. Perform and record a separate eligible probe with its own valid-at-start receipt
   and fresh TV07 or TV10 observation. The new operation must match the same
   intended VM/resource/endpoint obligation, not a replacement that hides failure.
   Match the original scope's VM plus disk/filesystem/test-directory/probe-size or
   NIC/Endpoint.id and frozen endpoint destination/method/port/criterion. Boot IDs
   may differ only when the new current boot has its own eligible start and fresh
   prerequisites; both original and new boot identities remain explicit. Changing
   the resource or endpoint criterion is not recovery of that original obligation.
4. Record the existing correction event against that issue with action_ref pointing
   to the new probe, then resolve with the fresh passing bound recheck references.
   The derived `probe_recovered` condition requires this full chain, current rechecks
   and all matching blocking issues resolved. Only then may the prior probe cease
   blocking current TV11. Neither its outcome nor its historical qualification
   changes. Missing/expired review on the new probe, wrong recovery linkage or a
   stale recheck leaves the original blocker. A note/inspection alone cannot clear it.

This narrowly qualified new check is not same-operation completion: display both
actual probe executions, linked recovery and unchanged historical failure. No other
action kind may use `recovery_of`. Reopening or later invalidation of its rechecks
restores the current recovery gap until the required evidence is refreshed.

## Schema 6 envelope and event journal

The exact envelope is `{schema, record_id, created_at, base, template_vm}` with integer
schema=6. `base` is a complete immutable schema5 record. `template_vm` has exactly
`{ruleset, sources, events}`, with constants
`olvm-template-vm-2026-11-20.1` and `oracle-2026-11-20-template-vm-1`.
Unknown revisions reject; sources do not automatically follow website updates.

Every new event has exactly `{id, sequence, kind, at, origin, payload}`. Sequence is
contiguous from1, supply times nondecreasing, IDs unique within the owner. Origin
is explicitly `administrator-supplied` or `synthetic` on **every** event, including
lifecycle/issues/corrections. Aggregate provenance is the union across the seed,
every repeated/reconciled snapshot and all new events. Later real observations
cannot erase a synthetic history. Missing origin is never inferred as real.

| Kind | Exact payload and replay rule |
| --- | --- |
| `plan` | `{plan, previous_ref, effective_at}`; plan uses contract above, previous_ref null only for initial plan otherwise prior plan Ref; effective_at Time or null for unknown. Compare semantic dependencies and increment relevant generations. |
| `cycle` | `{name, start, expiry, reviewer, rationale}`; start/expiry Time, start<=event.at<expiry, start no earlier than the previous cycle start and expiry no later than current upstream horizon; opens a new verification cycle, preserves old evidence and requires new observations for completion. |
| `upstream-reconcile` | On the two-host SHE VM-data walkthrough use `{events, previous_digest, new_digest, previous_ref}`. Append the schema 5 event suffix to the retained storage record and verify the digest before and after. Earlier rulesets use `{record, previous_ref}` with a complete schema 5 snapshot. Both forms verify the same owner, creation time, base, exact event prefix and prior reconciliation reference (null for the first). Replay at the event time to derive changes. |
| `bind` | `{binding, plan_ref, action_refs, evidence_refs, reviewer, rationale, effective_at}`; explicit observed/current object mapping. Prior action refs may be empty for verified existing state; no implied historical creation. Validate expected and actual mappings independently; mismatches remain visible. |
| `observe` | Exact observation payload defined above, check TV01–TV10 only. Type/resource/chronology validation then derived assessment. |
| `review` | `{action, request_id, plan_ref, binding_ref, scope, cycle_ref, prerequisite_refs, generations, expiry, recovery_of, reviewer, rationale}`; scope uses the exact per-action contract above, other refs are earlier only. recovery_of is null except the explicitly qualified fresh-probe route, where it references the earlier same-kind original probe action and matching issue is among prerequisite_refs; new probe request IDs are unique within the lineage. binding_ref may be null exactly when no target binding exists yet, as before first import; required earlier objects/checks must still exist for the selected action. expiry equals the earliest current schema6/schema5/deployment/preparation cycle expiry, computed by replay; store generation vector computed by replay; reject a supplied vector not equal to replay. Refuse if required evidence/qualification or non-exempt history blockers remain. |
| `action` | Exact native payload above. Compare receipt, original plan, actual start/effects separately from current binding and current qualification. |
| `action-progress` | Exact same-operation payload above, with earlier original action and latest previous-report refs. Preserve one execution and immutable initial binding/receipt/start; derive eligibility/holds from the chain without overwriting reports. |
| `issue` | `{subject_ref, check, expected, observed, impact, owner, blocking, evidence_refs}`; check null or TV01–TV10, blocking boolean. Preserve original issue. |
| `correction` | `{issue_ref, action_ref, attempted_at, result, decision, evidence_refs}`; earlier issue; action_ref null for an unexecuted decision, result proposed/succeeded/partial/failed/unknown. A proposal is not a performed correction. |
| `resolve` | `{issue_ref, correction_ref, recheck_refs, reviewer, rationale}`; earlier correction of same issue and fresh passing bound observations after actual correction. No comment-only resolution. |
| `reopen` | `{reason, previous_cycle_ref}`; previous_cycle_ref is null exactly when no prior schema6 cycle exists, otherwise the latest prior cycle Ref; retains original facts/times, invalidates prior readiness and requires a new cycle and new observations. |

`generations` has exactly `{upstream, plan, artifact, template, vm, boot, placement,
storage, network, cycle}` with nonnegative integer values computed by replay.
Every evidence/reference list is bounded to100, nonempty where required, unique,
and references the precise original owner and event ID. Values are immutable facts;
later correction creates a new event rather than editing a stored one.

## Timing, ownership and current qualification

Validate outer creation even when events is empty: `created_at <= fixed_now`.
Validate initial schema5 at schema6 creation time, reconciled snapshots at their
enclosing event time, and event.at between creation and fixed_now. Plan/binding effective_at must be no later than its event.at; null means unknown,
never assumed to be the report time. An event cannot
reference a future event even at the same timestamp; sequence and nested prior
snapshot order determine availability. Do not make a forward reference valid by
validating against the final document's full ID inventory.

For new observations, collection time is no later than supply time and no earlier
than the current cycle and required facts' effective time. Postchecks cannot
predate the action effects they claim to verify. Native start/end obey
start<=end<=supply where end is known; a valid receipt requires receipt.at<=start<receipt.expiry and binds
the action/request/original plan. The effective current horizon is the earliest
applicable schema6/schema5/deployment/preparation cycle expiry; at that horizon
current evidence/reviews expire. Reopen/cycle changes invalidate current receipts
without rewriting historical actions that were valid at their actual start. An action with missing/stale prerequisites remains
recordable but unqualified; do not rewrite its actual times. Correction attempts
and rechecks are chronologically ordered against the same issue/resource.

Historical qualification uses the receipt's plan and prerequisites **at actual
start**, not the latest plan at late report time. Reconcile all upstream changes:
an affecting change effective before or at start disqualifies that receipt; unknown
effective time yields uncertainty/unqualified status. A change strictly after a
completed action does not retroactively invalidate valid-at-start evidence. An
affecting change during an action leaves start qualification and actual effects
visible but requires fresh current postchecks; do not infer atomic success.

Equal-time invalidation increments generations and wins over older observations.
A new cycle alone never renews old facts. Reopening/plan edits/upstream edits/binding
changes invalidate affected dependencies immediately; unfinished linked upstream
drafts gate reviews until explicitly settled and reconciled. Unknown earlier
changes invalidate all potentially affected evidence. A late report can therefore
be historically qualified while its current projection is stale or mismatched.

| Change | Minimum affected checks |
| --- | --- |
| Topology/Engine/DC/cluster, intended domain/backing/network or unresolved upstream issue | TV02–TV11 and affected action reviews; artifact bytes alone may remain historical evidence. |
| Artifact/build/digest/import route or template/version/ancestry | TV01 or TV02 as applicable, then TV03–TV11. |
| VM identity/configuration/disks/NICs | TV04 onward as applicable; creation ancestry remains immutable historical evidence, never rebound. |
| Boot/initialization alone | TV05–TV11 guest observations and related reviews; retain TV04 creation/configuration evidence if those facts did not change. The start receipt requires stopped eligibility at start, not throughout later acceptance. |
| Actual host/placement or host storage/network generation | TV05–TV11 current guest checks; retained creation ancestry remains historical. |
| Disk/filesystem/mount/permission/capacity change | TV06/07 and TV11; relevant resource review also stale. |
| NIC/MAC/profile/address/route/DNS/endpoint change | TV08–TV10 and TV11 as applicable. |

Peer-host upstream evidence is independently required. A current guest check binds
the actual host and all relevant VM/boot/disk/NIC generations; it supplies no guest
evidence for the other host. Migration would require a separately designed action
and post-move verification, not reuse of TV05–TV10 collected on the old host.

Extend owner validation explicitly to schema6: distinguish record ID from event
ID, identify schema/creation/lineage as the logical owner, and reserve every retained
record ID. Reject different owners sharing an ID, including outer versus embedded
owners. Repeated identical historical snapshots of the same owner are permitted;
divergent versions need valid append-only reconciliation. Same-ID events of the
same owner must have identical original bytes wherever repeated. Event IDs in
different owners require fully qualified refs; no global name shortcut.

## Size limits and compatibility

Static inspection of the accepted schema5 code found root-depth24 and 4 MiB limits
applied before schema dispatch. Another depth24 wrapper cannot accept every valid
schema5 subtree. **The approved design uses a separate schema6 reader with root-depth29**, preserving
all old validators unchanged. The seed starts at depth 1. For full-snapshot rulesets an `upstream-reconcile`
snapshot at `template_vm.events[n].payload.record` starts at depth 5. Its allowed
old depth24 therefore needs29. Schema6-in-schema6 recursion is forbidden. All other
schema6 shapes must also fit29; explicit parsing rejects excessive nesting.

Retain bounded regular-file/no-symlink reads, duplicate-key rejection, strict finite
numbers, UTF-8 handling and detached validation/replay. Both input bytes and the
canonical indented UTF-8 serialization must be <=4 MiB. Do not reuse the existing
depth24 `read_payload()` unchanged for schema6. Validate every embedded schema5
independently under its old depth24 and all its old budgets/semantics.

| Whole schema6 retained content | Maximum and counting rule |
| --- | --- |
| Events | 2,500 across **every serialized occurrence**, including nested/repeated snapshots. |
| Native action reports and receipts | 500; all old actions/receipts, action/review events and every new action-progress report. Progress counts against this storage budget even though it is not another native execution. |
| Observations and history | 1,000; all old observation/history collections and observe events, including new TV rows. |
| Snapshots and receipts | 100; old snapshots/base-reconcile/review plus new upstream-reconcile/review. Each new snapshot kind must be counted explicitly. |
| Issues | 200 across all histories and issue events. |
| Corrections/resolutions | 500 across old transitions/corrections/resolutions and new correction/resolve events. |
| Current projections | TV+SN+deployment observations<=100; B+P04 adapter observations<=200; derived B+P04 obligations<=200. All old schema3 A/current/history limits still apply independently. |

Repeated serialized snapshots count again, even if logically identical. Aggregate
counters traverse the entire actual serialized tree using a closed set of known
schema/kind rules; no unchecked wrapper escape. The constructor/save/import
preflights depth, bytes and all counters. A valid schema5 can leave insufficient
room for even an empty useful continuation: reject transactionally and preserve
the original, with the exceeded budget explained. Never drop history, deduplicate
serialized evidence silently, enlarge old limits or claim every schema5 fits.
A separately qualified continuation/archival strategy is future work.

Schemas1–5 import as historical previews under their original validators and
labels. An explicit **Continue schema5** creates an empty schema6 journal and new
owner/creation time, no plan/observations/receipts invented. Invalid import preserves
active state, selection and all drafts. Valid historical preview also preserves
active work; replacing/continuing it requires explicit local action. Valid schema6
open appends a reopen lifecycle event with explicit origin, subject to available
budgets; if no room, offer immutable preview without claiming writable readiness.

## Drafts, issues and export

Keep independent drafts for plan/binding, review/action, observation, issue creation,
correction, resolution and lifecycle/import. A successful action may clear only its
own submitted draft. If an operation cannot preserve an unrelated draft, refuse it
with the pending group identified. Saving/exporting/continuing must settle drafts
by explicit record or discard; no automatic discard. Failed imports never mutate
drafts or the active record. Switching check/subject cannot silently erase input.

Retained history and JSON/HTML must expose original owner/event IDs, observation,
review/start/end/supply times, origins, exact intended/actual bindings, actual effects
versus start/current qualification, stale/superseded evidence, unknown outcomes,
issues/corrections/rechecks and remaining obligations. A new recheck form may copy
values for convenience only with collection time blank and no inherited pass.
Escape all text, wrap long identifiers/paths, avoid secret-bearing embedded output,
and retain Practice only labeling in every view/export. No live claim can follow
solely from a passing saved record.

## Implementation acceptance matrix

These remain the implementation acceptance requirements. Their original approval was a design review; subsequent test results and native acceptance must be reported separately.
Exercise both standalone and SHE, preserving all earlier notebook controls.

| Scenario | Required observation |
| --- | --- |
| Complete current standalone/SHE synthetic route | Correct template→new VM ancestry, current guest checks and derived TV11; both remain Practice only. SHE Engine objects/capacity distinct. |
| OVA/QCOW2/wrong checksum/unsupported route or guest | Exact mismatch retained, affected mutation blocked; no VM-only substitution. |
| Existing registered template | Inspection qualifies facts; no fabricated import; new-VM creation still mandatory. Existing running appliance alone fails the outcome. |
| Wrong template/version/VM/disk/NIC/domain/profile returned | Actual IDs retained as failed/mismatched effects, plan unchanged; malformed owner refs still rejected structurally. |
| Partial import/create, missing returned ID, unknown effect | Intent consumed/held; no duplicate create via renamed request; residuals visible and qualified recovery required. |
| Pre-action gating | First import needs no template; create needs no future VM; boot needs no future guest; probe needs no future success. |
| Late action after plan/upstream change | Historical receipt remains bound to old plan; effective-before/equal/unknown changes disqualify correctly; later change leaves current projection stale. |
| Successful start with missing/expired/effectively invalidated review | Matching guest/boot results remain retained, but TV05 and TV11 are UNQUALIFIED; no issue event is needed for the derived blocker. A new inspection, cycle or receipt cannot qualify the historical start. |
| Successful file/connectivity probe with missing/expired/effectively invalidated review | Matching digest/traffic remains actual evidence; TV07 or the affected TV10 and TV11 remain UNQUALIFIED. Include exact-expiry start and late-known effective-before/equal-start invalidation. |
| Valid-at-start late start/probe report | Original receipt, identity/effects and known end qualify the operation despite late supply; fresh/current postchecks referencing the available final report may pass. Later current changes require rechecks, not rewritten history. |
| Existing-template positive and laundering negative | Eligible independent inspection passes TV03 without an invented import; new VM and start remain required. Recorded unqualified/incomplete import remains a history blocker despite later inspection. |
| Explicit fresh-probe recovery | New valid-at-start same-obligation probe, new file artifact when applicable, linked issue/correction/resolution and fresh bound recheck clear only the original probe's current blocker. Old outcome/qualification unchanged; unrelated blockers, unknown end, wrong linkage, expired new review or stale recheck still block. |
| Qualified import ongoing to final success | Original A/task T, partial/no-end/transfer-started report, then linked completion of T returning U: one native execution, original receipt/start/request preserved, hold cleared only on eligible final success and fresh TV03. No corrective mutation needed. |
| Late/future/wrong-operation progress | Late actual completion may be retained with correct original timing; future end/effects and structural forward/wrong-owner refs reject. Wrong native task/object or changed known end is retained as conflict and cannot clear holds. |
| Failed/unknown/terminal progress | Unknown stays held until conclusive same-operation evidence; terminal failure/partial stays blocking. Identical terminal repeat is corroboration only; conflicting success-after-failure or terminal-to-ongoing regression blocks without overwriting facts. |
| Completion versus observation sequence | TV03/05/07/10 referencing an earlier incomplete report never gains qualification retroactively from later completion. A new observation event may cite the final report with preserved actual collection time, current cycle and effect-time checks. |
| Progress budgets and partial creation effects | Every progress report counts in event/action-report budgets, while displayed execution count stays one. Earlier observed creation consumes intent once; final report never creates a duplicate request or removes earlier actual effects. |
| Per-endpoint receipt and recovery scope | Two endpoints with shared NIC/DNS prerequisites remain distinct: a qualified probe for endpoint A cannot pass TV10 or clear a prior failure for B. Changed destination/method/port/criterion or wrong disk/filesystem scope fails recovery; original scope is immutable across progress. |
| Progress attribution and uncertainty markers | Matching known task IDs plus unverified/mismatched operation comparison cannot advance projection or clear holds. A matched report may resolve earlier unknown/none-observed markers into evidenced effects, preserving the original report; it may not remove previously positive effects. |
| Equal-time revisions, expiry and new cycle/reopen | Generations change; original evidence/time retained; no automatic freshness; receipt-start exactly at expiry is unqualified; empty-journal reopen with null prior cycle remains unready. |
| Guest omissions or wrong mapping | Up/IP display/UUID-only mapping cannot pass; extra disk/NIC or multi-device filesystem stops the bounded route; missing disk/NIC/DNS/required endpoint stays missing or failed. |
| Tiny I/O success/failure | Exact bytes/digests/location/boot bindings required; cached read does not claim durability; failures require new qualified recheck. |
| Host move, reboot, address/profile/disk change | Relevant guest evidence becomes stale, peer operation/migration remains unproven. |
| DNS/service boundaries | Hosts lookup or explicit-server-only query cannot overclaim configured path; ICMP differs from service success; self/loopback/local-address probes never satisfy TV10; no Internet default. |
| All-event provenance | Synthetic lifecycle/issue/correction or any old snapshot taints aggregate as Practice only even after real rechecks. |
| Chronology/reference/owner corruption | Future outer creation including empty journal, future embedded times, forward/wrong-type/cross-owner refs and duplicate owners reject; same-owner repeated history accepted only unchanged. |
| Bounds | Boundary and boundary+1 for byte/depth/counters/collections; nested/repeated snapshots counted; depth29 case accepted by new reader only when every old subtree validates; no silent truncation. |
| Immutable history/unsupported versions | Altered schema5 prefix/base or unknown schema/rules/source revision rejects transactionally. |
| Independent drafts and rejected import | Issue/correction/resolution and unrelated forms retain inputs/selection; no import or check switch loses work. |
| Save/restart/reopen and visible export | Original IDs/times/origins persist; new cycle/fresh observations required; long refs and escaped text readable; actual-versus-qualified history and pending migration/maintenance/scripts visible. |

Native VS Code validation must distinguish direct keyboard entry from fixture-
assisted scenarios, and independently review both topology diagrams, retained
history, blank new-time controls and saved HTML. Offline/synthetic results may
validate notebook behavior only. Actual Oracle image import, guest boot/I/O/DNS,
support qualification and full PoC acceptance need separate authorized live work.
