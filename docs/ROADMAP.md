# Roadmap

This roadmap is directional. An item is complete only when code, tests, documentation, and review evidence exist in the repository.

## Foundation
- [x] Repository baseline and development branch
- [x] Evidence-level model
- [x] Metric 3D envelope model
- [x] Conservative preliminary envelope assessment
- [x] Hosted CI on Windows and Linux
- [x] Initial typed records for vehicle platforms, power units, transmissions, mounting points and interfaces
- [x] Conservative interface-identity assessment
- [x] Field-level measurement records with explicit units and uncertainty
- [x] Immutable, contiguous measurement revision history
- [x] Required-data readiness gate
- [x] SQLite schema migration v1 and append-only measurement repository
- [ ] Per-field source conflict resolution and audit events
- [x] SQLite online backup and validated atomic restore (local file workflow)
- [ ] Encryption-at-rest strategy, backup scheduling, retention and off-site recovery
- [x] Strict versioned JSON export/import for measurement histories (schema v1, transactional no-overwrite import)

## Engineering workflows
- [x] Initial application service for measurement recording, readiness and JSON interchange
- [x] Phase 1 swap-project persistence: optional vehicle/powertrain records, measurement field-path links, notes, timezone-aware timestamps, transactional SQLite migration v2, service layer and deterministic conflict-safe JSON interchange
- [ ] Vehicle and powertrain catalogue with source traceability
- [ ] Multi-constraint packaging and interface checks
- [ ] EV conversion planning and high-voltage safety checklist
- [ ] Measurement and 3D scan import workflow in the desktop UI (domain import, calibration and registration increments are implemented below)
- [ ] CAD adapter and preliminary parametric outputs
- [ ] Engineering review, sign-off and audit trail

## Product experience
- [ ] Desktop shell and navigation
- [ ] Simple, Technical and Workshop workflows
- [ ] Portuguese (Portugal) default localization and language packs
- [ ] ONER assistant with approval-gated changes
- [ ] Packaging, installer, update and recovery flows

## Release gates
- [ ] Domain and application test coverage
- [ ] Windows packaging and clean-machine installation tests
- [ ] Security and dependency review
- [ ] Engineering validation of every published calculation
- [ ] Legal, privacy and licensing review


## Compatibility screening increment

- Deterministic first-pass assessment for engine-bay envelope, bellhousing identity and declared torque limit.
- Missing evidence blocks a positive screening result; known mismatches mark the combination incompatible.
- Mounting geometry and transmission packaging are explicitly not assessed and force engineering review.
- This is not a fitment, safety, roadworthiness or manufacturing approval.


## CAD, visualization and manufacturing outputs (product requirement)

The product goal is to support the user from engine/vehicle selection through preliminary design of engine mounts, bellhousing adapters, plates, spacers and related swap components, with reviewable visualization and multi-format technical output. This is a roadmap requirement, not an implemented capability.

### Planned output formats
- **PDF**: readable technical drawing/report with orthographic views, sections, dimensions, tolerances, materials, notes, revision, evidence and engineering status.
- **SVG**: vector 2D profiles and presentation geometry where suitable; not a substitute for process-specific CAM validation.
- **DXF**: 2D manufacturing exchange for compatible CAD/CAM, laser/plasma/CNC workflows; validate units, scale, layers, kerf, nesting and machine/process constraints separately.
- **STEP (.step/.stp)**: interoperable solid model for downstream CAD inspection and editing.
- **STL / 3MF**: mesh exports for visualization/prototyping; never imply printed parts are structurally suitable merely because the mesh is valid.
- **Project JSON**: parameters, geometry, references, evidence/provenance, units, uncertainty, revisions and approvals.

### Planned CAD workflow
1. Gather verified engine, gearbox and vehicle data; ask for missing critical measurements.
2. Establish coordinate frames and calibrated scan/measurement references.
3. Create parametric design templates for mounts, adapter plates, bellhousing adapters and spacers.
4. Assemble the swap in an interactive 3D viewer; check placement, alignment, clearances and interference.
5. Run geometry and design-rule checks; structural adequacy remains a separate review/analysis scope.
6. Generate drawings and export formats from a single versioned source model.
7. Package outputs with revision, provenance, validation report and human approval record.

### Roadmap status
- [x] Conservative mounting-point set comparison (same explicitly registered datum; no transforms inferred)
- [x] Explicit rigid coordinate transforms between named frames; measured registration is implemented in a later increment below
- [x] Installed powertrain placement / packaging screening model (envelope/AABB level; see increments below)
- [x] 3D scan/mesh import, scale calibration and datum registration (CSV point clouds, ASCII PLY/OBJ meshes; review-required, see increments below)
- [ ] CAD backend selection and parametric model abstraction
- [ ] Parametric mount and adapter/bellhousing templates
- [ ] Interactive 3D assembly viewer and interference checks
- [ ] Technical drawing generation (PDF)
- [ ] 2D exports (SVG and DXF) with process-specific checks
- [ ] Solid/mesh exports (STEP, STL, 3MF)
- [ ] Revision-controlled engineering package and approval gate

**Release gate:** all generated design/drawing/mesh outputs remain **PRELIMINARY — NOT FOR MANUFACTURE — ENGINEERING REVIEW REQUIRED** until an explicit documented engineering review is recorded. Automated geometric checks are not structural validation, alignment certification, vehicle approval or manufacturing release.


## Mounting-point geometry screening increment

Implemented comparison of two named 3D mounting-point sets only after caller explicitly declares a common registered datum and both sets use that frame. Coordinate tolerance is axis-wise in millimetres. Identifier correspondence is checked but coordinates must also match. Missing data, frame mismatch, point-count/ID mismatch and geometry mismatch are explicit outcomes. Confirmed geometry yields only a preliminary geometry match; non-confirmed evidence forces review. No coordinate transformations, structural/load-path assessment, fastener/weld design or dynamic-clearance checks are implemented.


## Measured registration increment

- [x] Explicit point correspondence model with unique IDs, finite coordinates and evidence
- [x] Pure-Python no-scale rigid registration using quaternion fit
- [x] Minimum-point, duplicate-ID and collinearity checks
- [x] Per-point residual, RMS residual and maximum residual reporting
- [x] Configurable geometric residual thresholds and review-required output
- [ ] Scan calibration, uncertainty propagation, outlier detection and human datum confirmation


## Transformed mount-point comparison

- [x] Apply an explicit frame-matching rigid transform before comparing named mount points
- [x] Gate positive preliminary geometry match on confirmed point and transform evidence
- [x] Test frame mismatch, geometry mismatch, missing transform and review-required evidence
- [ ] Physical datum validation and uncertainty propagation remain future work


## Envelope placement increment

- [x] Explicit frame-bounded packaging volume model
- [x] Transform a centred unit envelope and conservatively calculate axis-aligned bounds
- [x] Report six boundary clearances and distinguish outside-volume from clearance-shortfall
- [x] Evidence and frame gates, with review-required result for non-confirmed inputs
- [ ] Multi-component collision, service-access, dynamic movement and uncertainty checks


## Pairwise placed-component screening

- [x] Explicit placed component records with named transforms into a common frame
- [x] Pairwise conservative AABB interference and Euclidean separation screening
- [x] Distinct interference/clearance/review/preliminary-clear states
- [x] Evidence and frame checks
- [ ] Mesh-level collision, dynamic clearance, service access and uncertainty propagation


## Integrated powertrain packaging increment

- [x] Aggregate engine/gearbox/auxiliary-style placed component envelopes against one explicit bounded vehicle volume
- [x] Run pairwise AABB collision/clearance checks across all components
- [x] Conservative aggregate status with missing-data, frame, outside-volume, interference, clearance and evidence gates
- [ ] Vehicle model integration, datum uncertainty, dynamic movement, service access and component-specific geometry remain future work


## Clearance uncertainty increment

- [x] Optional axis-wise boundary uncertainty for packaging volumes
- [x] Optional combined component envelope/placement uncertainty budget
- [x] Conservatively reduce boundary clearances and expand pairwise AABBs
- [x] Missing uncertainty budgets force review instead of positive clearance approval
- [ ] Angular uncertainty, correlation, statistical confidence, thermal/dynamic motion and flexible geometry remain unmodelled


## Integrated swap-candidate increment

- [x] Combine vehicle/power-unit/transmission compatibility with aggregate installed packaging
- [x] Require explicit engine/transmission placements by catalogue identifiers
- [x] Validate placed envelopes against catalogue envelope values
- [x] Integrate explicit transformed mount-point comparison and separate tolerance parameter
- [x] Aggregate incompatible/insufficient/review/preliminary states conservatively
- [ ] Expand catalogue installation datums and vehicle-specific measured mount/packaging datasets; compatibility's structural/mount/transmission criteria remain not fully assessed


## Scan CSV import increment

- [x] Strict XYZ CSV parsing with optional point IDs
- [x] Explicit mm/cm/m/in conversion and header/unit consistency validation
- [x] Optional scalar/axis-wise uncertainty import and review gate when absent
- [x] Finite coordinates, duplicate IDs, malformed rows and point-count limit checks
- [ ] STL import, filtering and outlier review remain future work (PLY/OBJ import, scan calibration and frame registration were implemented in later increments below)


## Scan importer scale increment

- [x] Incremental CSV row parsing to avoid an intermediate full-row list
- [x] Skip blank lines while preserving reader line numbers
- [x] Validate coordinate and uncertainty header unit consistency
- [ ] File-backed streaming, progress/cancellation and STL import remain future work (PLY/OBJ import, calibration and scan alignment were implemented in later increments below)


## Scan scale calibration increment

- [x] Calibrate a uniform point-cloud scale from at least two explicit known reference lengths
- [x] Require unique point pairs, existing point IDs and non-zero measured lengths
- [x] Enforce a configurable maximum relative disagreement between reference-derived scale factors
- [x] Apply scale about an explicit origin and propagate available point uncertainty conservatively
- [x] Keep calibrated datasets review-required; no metrology certification
- [ ] Rotation/translation registration, uncertainty model validation, outlier review and file-backed streaming remain future work


## Applying frame registration to scan datasets

- [x] Apply an explicit no-scale rigid transform to every imported point
- [x] Require exact ID and source-coordinate matches for registration correspondences
- [x] Preserve point identifiers and set the explicit target frame
- [x] Propagate axis-wise uncertainty conservatively through the absolute rotation matrix
- [x] Record fit residuals and retain mandatory engineering review
- [ ] Physical datum confirmation, uncertainty correlation, outlier review and scan accuracy validation remain future work


## Initial polygon mesh import

- [x] Import ASCII PLY vertices and polygon faces with explicit units and coordinate frame
- [x] Import OBJ vertices, polygon faces, negative indices and slash-form face references
- [x] Validate finite coordinates, topology indices, face cardinality and configured vertex/face limits
- [x] Preserve polygon faces and record provenance/engineering-review limitations
- [ ] Binary PLY, normals/materials, mesh repair, watertight/manifold checks and file-backed streaming remain future work


## First usable product — Phase 1: swap-project persistence

- [x] Create, list, open and update local swap projects through an application service.
- [x] Persist optional vehicle, power-unit and transmission domain records without filling unknown data.
- [x] Preserve nested evidence, interfaces, envelopes, mounting points and measurement field-path references.
- [x] Add SQLite migration v2 without replacing measurement schema/data; reuse online backup and validated restore.
- [x] Deterministic strict JSON export/import with explicit conflict errors and atomic no-overwrite imports.
- [ ] User end-to-end verification on the target Windows machine.
- [ ] Phase 2 desktop main screen and PT-PT vehicle/engine/gearbox registration.


## First usable product — Phase 2 (first reviewable slice)

- [x] Optional PySide6 UI extra; core dependencies remain empty.
- [x] Qt-independent project workspace presentation model using `SwapProjectService`.
- [x] PT-PT desktop window with permanent engineering safety notice.
- [x] Local project list, create, open and save operations; project notes editable.
- [x] Per-user local SQLite default path and explicit `--database` override.
- [x] Module entry point: `python -m swapmaster`.
- [x] Automated presentation-model tests and offscreen Qt window test.
- [ ] User end-to-end verification on the target Windows machine.
- [ ] Phase 2 follow-up: vehicle, power-unit and transmission data-entry forms with evidence/source capture.
- [ ] Phase 3: measurement screen and first plain-language preliminary assessment.


## First usable product — Phase 2 catalogue forms (second reviewable slice)

- [x] Optional vehicle, power-unit and transmission records edited in the PT-PT desktop workspace.
- [x] Required identity fields enforced per record; blank sections remain absent and display as missing.
- [x] Optional mass, power and torque values; decimal comma accepted, invalid and non-positive values rejected.
- [x] Existing evidence levels mapped to Medido, Documentado, Estimado and Desconhecido without promoting unknown data.
- [x] Application-generated catalogue identifiers; Qt-independent validation through the workspace boundary.
- [x] Save/reopen through `SwapProjectService` without changing domain models or JSON schema.
- [ ] User end-to-end verification of all forms on the target Windows machine.
- [ ] Phase 3 measurement screen and first preliminary assessment remain out of scope.


## Fase 3 — primeira fatia: medições e dados em falta

- [x] Ecrã PT-PT para registar medições associadas ao projeto aberto.
- [x] Caminhos internos gerados a partir da descrição e ligados a `measurement_field_paths`.
- [x] Origem, fonte/método, unidade e incerteza opcional com validação localizada e vírgula decimal.
- [x] Consulta de histórico imutável; correções acrescentam uma revisão.
- [x] Vista «O que falta» para registos ausentes, origens desconhecidas e medições associadas ainda sem histórico.
- [x] Primeira avaliação PT-PT com três estados conservadores e razões ligadas aos dados existentes.
- [ ] Definição validada dos campos/dimensões/interfaces obrigatórios; não presumir requisitos sem dados de produto.

Esta fatia não altera os modelos de medição nem o esquema SQLite. A persistência é feita pelos serviços e repositórios existentes. A primeira avaliação em linguagem simples foi entregue numa fatia posterior, sem adicionar formulários dimensionais nem presumir campos obrigatórios.


## Fase 3 — segunda fatia: primeira avaliação em linguagem simples

- [x] Painel PT-PT com «Dados insuficientes», «Precisa de revisão de engenharia» e «Candidato preliminar».
- [x] Razões baseadas em registos presentes/ausentes, evidência, medições e histórico associado.
- [x] Executar a avaliação de compatibilidade existente apenas quando os seus dados de entrada estão presentes.
- [x] Traduzir os critérios relevantes para linguagem simples em português europeu.
- [x] Manter o aviso preliminar e impedir resultados positivos quando há critérios por avaliar ou evidência não confirmada.
- [ ] Recolher e validar dimensões, interfaces, posições de instalação e dados de fixação em fatias futuras, caso aprovadas.

A avaliação existente mantém os critérios de geometria de fixação e acondicionamento da caixa por avaliar. Assim, nesta versão, «Candidato preliminar» permanece bloqueado por desenho; não se fabrica um resultado positivo com dados incompletos nem se contorna a avaliação de domínio. Esta entrega não altera modelos, esquema SQLite ou dependências centrais.
