# Architecture baseline

## Implemented domain increments

- `domain/evidence.py`: provenance and confidence level for engineering inputs.
- `domain/dimensions.py`: validated axis-aligned metric envelope.
- `domain/fitment.py`: conservative bounding-box comparison.
- `domain/catalog.py`: immutable records for vehicle platforms, propulsion units, transmissions, mounting points and named interfaces; deterministic interface-identity assessment.
- `domain/measurement.py`: field-level values with explicit units, evidence, absolute uncertainty and immutable revision history; required-data readiness gate.
- `infrastructure/persistence/sqlite.py`: SQLite schema migration v1, append-only measurement repository, consistent backup, validated atomic restore and all-or-nothing history import.
- `infrastructure/persistence/measurement_json.py`: strict schema-v1 JSON export/import with deterministic ordering, duplicate-key rejection and domain-model validation.

The domain layer has no GUI, network, database, CAD, or AI dependency. Infrastructure adapts persistence to domain records.

## Units and coordinate conventions

- Envelope and mounting-point dimensions are expressed in millimetres.
- Mass is kilograms, power is kilowatts, and torque is newton-metres.
- Measurement units are explicit and never silently converted.
- Mounting-point coordinates must name their coordinate frame. Explicit rigid transformations between named frames and measured point registration are implemented (see below); no transform is inferred automatically.
- Catalogue-level evidence is retained for backward compatibility; new measurement workflows should use field-level `EngineeringDatum` records.

## Measurement provenance and revision history

Each datum stores a field path, numeric value (or explicit unknown), unit, evidence level, uncertainty, revision, timestamp and optional operator/source reference. Histories are immutable, contiguous and unit-consistent. Corrections append a new revision rather than overwriting prior evidence. Unit changes require an explicit migration.

The required-data gate returns blocked when a required value is absent, review-required when evidence is estimated/documented or uncertainty is unstated, and ready-for-engineering-review only when all required values are confirmed with uncertainty. The last state is not a fitment or safety approval.

## Persistence boundary

SQLite is the initial local persistence adapter. Schema migrations are versioned through `PRAGMA user_version` and recorded in `schema_migrations`. Measurement revisions use a composite primary key and are inserted in an explicit immediate transaction. The repository rejects revision overwrites and gaps. This is a local single-process persistence foundation, not yet a synchronized multi-user database or a full audit/event system. File backups use SQLite's online backup API and are integrity/schema checked before atomic publication. Restore validates the source and stages it beside the destination before `os.replace`; callers must close all destination users first. WAL sidecars block replacement. This does not provide encryption-at-rest, backup scheduling, retention, off-site replication, or recovery-point guarantees. Measurement histories can be exported as deterministic JSON schema v1. Import rejects unknown versions, extra/missing keys, duplicate JSON keys and duplicate field paths, and validates each datum through the domain models. Repository import is transactional and rejects any existing field path rather than merging or overwriting it.

## Interface assessment limits

A matching interface kind and identifier is only a preliminary identity match. It does not establish dimensional interchangeability, tolerances, bolt pattern, material suitability, load capacity, fastener specification, alignment, or safety. A positive result must never be treated as a fitment approval.

## Application service boundary

`application/measurement_service.py` exposes measurement recording, history retrieval, readiness assessment and JSON import/export through a repository protocol. The desktop presentation should call this service rather than SQLite directly. Domain validation remains authoritative; repository conflicts are surfaced to the caller and import is all-or-nothing.

## Planned boundaries

1. **Presentation** — desktop UI, localization, workflows and accessibility.
2. **Application services** — use cases, orchestration, approvals and audit events.
3. **Domain** — vehicles, powertrains, interfaces, measurements, constraints and assessments.
4. **Infrastructure** — repositories, import/export, external catalogues, CAD adapters and AI providers.

Dependencies should point inward. Domain logic must not import UI or provider SDKs.

## Data provenance

Every engineering datum should ultimately carry units, source, acquisition method, timestamp, author/device where appropriate, evidence level, uncertainty and revision. Conflicting sources must remain visible rather than silently overwritten.

## AI governance

AI can propose research, data changes, calculations to review, or code changes. It cannot silently apply a change. Every write action must present a human-readable diff and require explicit approval, then record who approved it and when.

## CAD and scanning roadmap

Scan CSV import, scale calibration, frame registration and ASCII PLY/OBJ mesh import are implemented as engineering-review inputs (see below). CAD generation, a 3D viewer and manufacturing exports are not implemented. Future work must preserve coordinate systems, scale calibration, reference points, uncertainty, source meshes, and review history. Generated parts must be marked NOT FOR MANUFACTURE until independent engineering validation.


### Compatibility screening

The domain-level `assess_powertrain_candidate` composes existing envelope and interface assessments with a torque-limit check. It returns named criterion results and a conservative aggregate status. Checks not yet implemented (mounting transformations and transmission packaging) are represented as `NOT_ASSESSED`, which prevents a positive candidate result. The service has no database, network or UI dependencies.


## CAD design, visualization and output package (planned)

The target product is not merely a fitment checker. It should help design preliminary engine mounts, bellhousing/adapter plates, spacers and related swap components from traceable vehicle/powertrain data, then visualize the installed assembly and export a coherent revision-controlled package. No CAD kernel, 3D viewer, scan workflow or manufacturing export is implemented yet.

### Source-of-truth model
A future parametric model must be the source for all outputs, avoiding independent/manual divergence between PDF, SVG, DXF, STEP and STL/3MF. Project data must retain units, coordinate frames, constraints, source references, measurement methods, uncertainty, revision and approval state.

### Planned export responsibilities
- PDF: dimensioned technical drawings/report, orthographic/section views, tolerance/material notes, revision and evidence summary.
- SVG: vector geometry/presentation and supported 2D profiles.
- DXF: CAD/CAM 2D interchange; require process checks for scale, units, layers, tool/kerf and machine-specific conditions.
- STEP: interoperable solid model.
- STL/3MF: tessellated model for prototype/visualization, not a structural-use endorsement.
- JSON: parameterized source data and provenance for reproducibility.

### Engineering boundaries
Interactive 3D review should check packaging, clearances, hole patterns, reference frames, alignment and collision risks. Mount structural strength, fasteners, welds, fatigue, material/process suitability, vibration, thermal/electrical safety and vehicle legality are separate engineering checks and cannot be inferred from geometric fit. Export packages should include revision identity and status labels; release for manufacture must be human approval-gated and evidence-backed.


## Mounting geometry screening

`domain/mounting_geometry.py` compares two 3D `MountingPoint` sets by identifier and axis-wise coordinate tolerance in millimetres. Both must already be registered to an explicitly declared shared datum; the service does not infer transforms or align point clouds. It rejects missing sets, frame mismatch, unequal point counts/IDs, or coordinate mismatch, and requires review for unconfirmed evidence. A preliminary match only establishes measured positional correspondence within tolerance, not load capacity, mount design, fatigue, vibration, fasteners/welds or safety.


## Coordinate transformations

`domain/coordinate_transform.py` provides explicit rigid transforms between named frames. Coordinates and translation use millimetres; rotations are active, right-handed 3x3 matrices applied to column vectors using `p_target = R * p_source + t`. Matrices must be orthonormal with determinant +1. Inversion uses the transpose and translated inverse; composition is allowed only when frame IDs connect. Evidence is retained and review-required evidence is not upgraded. This is not scan registration, best-fit alignment, uncertainty propagation or a physical alignment certification. Callers must establish and document the transform from measured/calibrated data; no automatic transform is inferred.


## Measured point registration

`domain/point_registration.py` registers two named frames from explicit point correspondences. It requires at least three unique IDs and a non-collinear source layout, computes a no-scale rigid transform using Davenport quaternion fitting with a pure-Python Jacobi eigensolver, and reports residual per point, RMS and maximum residual. Configurable residual limits determine only geometric fit status. The assessment always requires human review; registration is not datum validation, scan calibration, uncertainty propagation, outlier detection, tolerance certification or engineering approval. No automatic point selection or outlier rejection is performed.


## Transformed mounting-point comparison

`assess_transformed_mounting_geometry` compares named mount points using a caller-supplied rigid transform whose source/target frames must exactly match the point sets. It applies the transform explicitly, checks IDs and axis-wise tolerance, and requires review when point or transform evidence is non-confirmed. It does not solve, calibrate, or physically validate the transform and is not structural/fitment approval.


## Envelope placement screening

`domain/placement.py` screens an envelope against an explicit bounded volume using a caller-supplied rigid transform. It computes a conservative axis-aligned bounding box from the transformed centred envelope, boundary clearances and an optional required clearance. Frame mismatch, outside-volume and insufficient-clearance outcomes are distinct. A preliminary fit is only geometric screening; orientation is reduced to an AABB, and it does not detect component-to-component collisions, service access, dynamic movement, structural or safety issues. Non-confirmed envelope/transform/volume evidence requires review.


## Pairwise component collision screening

`domain/collision.py` compares placed components in a shared assembly frame using conservative transformed AABBs. It distinguishes frame mismatch, interference, insufficient clearance, review-required and preliminary clear. AABB checks can produce false positives and are not mesh-level collision, service-access, dynamic, structural or safety validation. Each component's envelope is centred on its local frame origin and its transform must be explicitly supplied.


## Integrated assembly packaging

`domain/assembly_packaging.py` aggregates individual envelope placement checks against an explicit vehicle packaging volume and pairwise placed-component AABB interference checks. It reports frame, outside-volume, interference, clearance, review and preliminary packaged states. Component placements are never inferred/optimised; a preliminary result is only screening and does not prove complete vehicle fit, dynamic clearance, service access, structural adequacy, thermal/electrical safety or legal approval.


## Axis-wise clearance uncertainty budgets

Placement and pairwise component screening now accept explicit axis-wise non-negative uncertainty budgets. Placement conservatively reduces each reported boundary clearance by the combined component and packaging-boundary budget; collision screening expands component AABBs by the declared target-frame budget. Missing budgets keep otherwise positive results review-required and report nominal geometry. Angular uncertainty, uncertainty correlations, thermal/dynamic motion and flexible geometry are not propagated. Budgets are inputs, not inferred statistical confidence intervals.


## Integrated swap candidate screening

`domain/swap_candidate.py` combines the existing compatibility criteria with aggregate assembly packaging and transformed mounting-point geometry. It requires explicitly placed engine and transmission components identified by catalogue IDs, and their envelopes must match the corresponding catalogue envelopes. The candidate status is incompatible, insufficient-data, engineering-review-required, or preliminary candidate; the compatibility service currently leaves mounting and transmission packaging unassessed, so the positive final state remains gated. Missing transforms, mount data, placement IDs or envelope provenance block a positive outcome.


## Scan CSV import

`domain/scan_import.py` imports strict XYZ CSV data into a named coordinate frame, supports mm/cm/m/in conversion, optional point IDs and scalar or axis-wise uncertainty, and enforces a point-count limit. Header coordinate units must agree with the explicit unit parameter. Missing uncertainty leaves the dataset review-required. Import does not calibrate, register, filter, reject outliers or validate scan accuracy. CSV point-cloud import is implemented here; ASCII PLY/OBJ polygon mesh import is implemented in `domain/mesh_import.py`. STL ingestion remains future work.


## Streaming scan import

The CSV importer now processes records incrementally rather than materializing all rows, preserving the configured maximum point count and physical line numbers while reducing intermediate memory overhead. It still receives text from the caller; a future application/file service must handle filesystem streaming, cancellation, progress and large-file UI. This does not replace scan calibration, registration or accuracy validation.


## Scan scale calibration

`domain/scan_calibration.py` applies one uniform scale to an imported point cloud using at least two explicit known reference lengths and a caller-declared origin. It reports each derived scale factor and maximum relative disagreement, rejects missing/duplicate/zero/inconsistent references, and propagates existing axis-wise uncertainty with a conservative scale-spread contribution. The result always remains review-required. It does not calibrate rotation/translation, correct non-uniform distortion, certify the reference artefact, register scan frames, filter outliers or validate physical acquisition accuracy.


## Applying registration to scan datasets

`domain/scan_registration.py` applies a rigid transform fitted from explicit point correspondences to every imported scan point. It requires correspondence IDs to exist in the dataset and source coordinates to match exactly, preventing stale or mismatched reference pairs. Point IDs are preserved, the target frame is explicit, and axis-wise uncertainty is conservatively propagated with the absolute rotation matrix. The dataset always remains review-required and records RMS/maximum residuals. This does not validate physical datums, certify scan accuracy, correct scale, reject outliers or establish engineering approval.


## Polygon mesh import boundary

`domain/mesh_import.py` imports ASCII PLY 1.0 and Wavefront OBJ vertices and polygon faces. Units are explicit and converted to millimetres; every dataset names its coordinate frame. Parsers enforce vertex/face count limits, finite coordinates, face cardinality and valid topology indices. OBJ negative indices and slash-form references are supported. PLY binary encoding is deliberately rejected. Normals, materials and textures are not retained, and no mesh repair, watertightness/manifold analysis, scale calibration or metrology certification is performed. Imported meshes remain engineering-review inputs, not manufacturing-ready geometry.


## Swap-project persistence (phase 1)

The `domain/project.py` `SwapProject` record groups optional vehicle, power-unit and transmission catalogue records, notes, stable measurement field-path references, an identifier, and timezone-aware creation/update timestamps. Missing vehicle or powertrain records are valid and remain absent; no values or evidence are inferred. Existing nested evidence, envelopes, interfaces and mounting-point records are serialized as complete domain values.

`application/swap_project_service.py` exposes create, get, list, update and deterministic JSON interchange through a repository protocol. The UI must use this service rather than SQLite directly. `SQLiteSwapProjectRepository` stores canonical schema-v1 project JSON in SQLite. Database migration v2 adds the project table while retaining measurement migration v1 and its records. Create/import collisions are explicit conflicts; import batches are transactional and never overwrite. The existing SQLite backup/validated restore workflow includes projects after migration v2. JSON import validates the complete document before storage and rejects duplicate keys, unsupported versions and malformed nested records.


## Desktop application boundary — phase 2 first slice

The optional `ui` extra installs PySide6; the core `dependencies` remains empty. `application/project_workspace.py` is the Qt-independent presentation model and calls only `SwapProjectService`. `ui/main_window.py` is a thin Portuguese (Portugal) widget layer. `python -m swapmaster` composes the local SQLite database, repository, service, workspace model and Qt window. The default database path follows per-user OS application-data conventions and can be overridden with `--database`. No account, cloud, network, or remote persistence is introduced. This first UI increment only supports project list/create/open/save and notes; vehicle, power-unit and transmission forms are deliberately deferred to the next UI increment.


## Desktop catalogue forms — phase 2 follow-up

`application/catalog_forms.py` is the Qt-independent presentation boundary for vehicle, power-unit and transmission forms. It creates complete existing domain records or `None`; partial identities are rejected before the project draft is changed. Internal identifiers are generated by the application. Numeric values are optional and parsed with Portuguese decimal-comma support; invalid, non-finite or non-positive values are rejected with localized messages. Evidence labels map to the existing `EvidenceLevel` values. Measured records require a method/source, documented records may carry a source, and unknown records carry no source or method. `ProjectWorkspace.update_catalog_records` validates all three forms atomically and updates the in-memory project only after all builders succeed. Persistence remains exclusively through `SwapProjectService`; Qt widgets do not access SQLite. No domain model or JSON schema changes are made.


## Desktop measurement presentation — phase 3 first slice

`application/measurement_workspace.py` is the Qt-independent presentation boundary for project-linked measurements. It generates a stable per-project field path from the user's plain-language description, links that path through `ProjectWorkspace`, and delegates revision persistence/history retrieval to the existing `MeasurementService`. `ui/measurement_panel.py` is a thin widget layer; it does not access SQLite. Corrections append a new immutable revision. The missing-data projection reports absent vehicle/power-unit/transmission records, unknown provenance, and linked measurement paths without history. No required-dimension catalogue is inferred from an empty project, and this increment does not yet produce the three-state preliminary compatibility assessment.


## Primeira avaliação em linguagem simples

`application/preliminary_assessment.py` projeta os dados do projeto, as origens das evidências, os históricos de medição associados e os resultados de `assess_powertrain_candidate` numa das três mensagens PT-PT. Não executa a avaliação de compatibilidade quando faltam veículo, motor, caixa, dimensões do compartimento/motor, identificadores das interfaces ou valores de binário necessários. Critérios ainda não avaliados e evidência não confirmada impedem «Candidato preliminar». A implementação atual deixa montagem e acondicionamento da caixa por avaliar, pelo que o resultado positivo permanece intencionalmente bloqueado.

`ui/preliminary_assessment_panel.py` é uma camada Qt fina e mantém o aviso preliminar visível. O painel atualiza depois de guardar o projeto ou registar uma medição. Não foram adicionados campos de dimensões, envelopes, pontos de montagem, tabelas obrigatórias ou alterações aos modelos e à persistência.
