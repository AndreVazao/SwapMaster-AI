# SwapMaster AI

**Engineering workspace for planning and validating engine swaps and electric-vehicle conversions.**

SwapMaster AI is an engineering-support desktop application. It is being developed in small, reviewable increments, with evidence-aware compatibility checks and explicit separation between measured, documented, estimated, and unknown data.

> **Development status:** early foundation. This repository is not a released product and must not be used as the sole basis for manufacturing or road-vehicle modifications.

## Project principles

- Never present an unverified fitment as confirmed.
- Keep source, measurement method, units, and confidence with engineering data.
- Treat mounts, adapters, battery enclosures, and drivetrain interfaces as safety-critical.
- Generate preliminary CAD only; outputs remain **NOT FOR MANUFACTURE** until independently checked and approved by qualified engineering review.
- Keep the desktop UI responsive and the calculation/domain layer testable without a GUI.
- Require explicit human approval before applying AI-proposed changes to project data or code.

## Initial technical direction

- Python 3.11+
- PySide6 desktop UI (introduced in a later implementation increment)
- Typed domain models and deterministic engineering calculations
- pytest for automated tests
- GitHub Actions for CI on hosted runners

The first increment establishes the domain foundation and CI. It intentionally does not claim automatic 3D scanning, validated CAD generation, structural analysis, homologation, or production readiness.

## Development

Create an environment and install development dependencies:

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest
```

## Evidence levels

| Level | Meaning |
|---|---|
| Confirmed | Verified against a traceable, applicable source or measurement |
| Documented | Stated by a source, not independently validated |
| Estimated | Approximation with method and assumptions recorded |
| Unknown | Missing, conflicting, or insufficient evidence |

## Safety boundary

SwapMaster AI is a planning and engineering-support tool, not a substitute for vehicle-specific inspection, load calculations, material and fastener verification, fatigue/vibration assessment, professional engineering sign-off, or applicable legal approval.

## Repository

- `main`: stable integration baseline
- `develop`: active development
- Changes should be delivered through focused pull requests with tests and documentation.

## Credits

Development: André Vazão  
AI-assisted architecture and engineering support: ChatGPT


## Desktop workspace (optional UI)

Install the desktop interface without adding Qt to the core dependencies:

```bash
python -m pip install -e ".[ui]"
python -m swapmaster
```

The first desktop increment provides a Portuguese (Portugal) project workspace: create, list, open and save local swap projects. The default SQLite file is stored in the current user's application-data directory. A custom local path can be supplied with `python -m swapmaster --database "C:\\caminho\\swapmaster.sqlite3"`. The application does not use accounts, cloud storage or network services.

For development and tests including the desktop UI, install `python -m pip install -e ".[dev,ui]"`. The core package remains usable and testable without PySide6.


### Vehicle, motor and gearbox records

The next desktop increment adds optional vehicle, motor and gearbox forms. Each record is either absent or complete in its required identity fields; missing records and optional numeric values remain explicitly absent. Evidence is captured as measured, documented, estimated or unknown. Measured entries require a source or method, and unknown entries never retain a claimed source. Numeric inputs accept decimal commas. This remains data entry only: no measurements workflow or compatibility assessment is included in this increment.


### Medições do projeto — primeira fatia da Fase 3

A área de medições permite registar valores com unidade explícita, incerteza opcional e origem (medido, documentado, estimado ou desconhecido). Os caminhos internos são gerados por projeto e associados a `measurement_field_paths`. O histórico é append-only: uma correção cria uma nova revisão e preserva as anteriores. A vista «O que falta» assinala registos ausentes, origens desconhecidas e caminhos de medição associados sem histórico. A lista de medições obrigatórias ainda não é definida pelo produto; não são inventadas dimensões ou interfaces. A avaliação preliminar em linguagem simples é uma fatia posterior.


### Primeira avaliação do projeto — segunda fatia da Fase 3

O painel «Primeira avaliação» apresenta «Dados insuficientes», «Precisa de revisão de engenharia» ou «Candidato preliminar», sempre com razões baseadas nos registos, evidências, medições e avaliação de compatibilidade existente. A avaliação de compatibilidade só é executada quando os dados exigidos pelos critérios existentes estão presentes. Dimensões, interfaces, posições de instalação e dados de fixação ausentes são explicitamente indicados; não são inferidos nem convertidos em medições obrigatórias inventadas.

A avaliação existente mantém critérios de fixação e acondicionamento da caixa por avaliar. Por isso, com a implementação atual, um resultado «Candidato preliminar» não é alcançável: esses critérios continuam a exigir revisão. O painel não contorna essa proteção. Todos os resultados são preliminares e não provam segurança, legalidade nem prontidão para fabricar.
