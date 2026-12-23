# SoilLoop

**Soil washing and water recycling simulator**

SoilLoop is a Python and Streamlit engineering screening tool for exploring how equilibrium partitioning, repeated soil washing and washwater recycling affect residual soil contamination and freshwater demand.

The model follows an illustrative homogeneous dry-soil batch through sequential washes. Users can modify soil mass, initial concentration, partition coefficient, liquid-to-solid ratio, number of stages, water recovery and dissolved contaminant capture.

## Features

- Stage-by-stage contaminant and water mass accounting.
- Contaminant fate and water consumption charts.
- Once-through, selected recycling and illustrative high-recovery comparisons.
- Two-variable sensitivity analysis of recovery and treatment efficiency.
- User-entered concentration target (not a regulatory standard).
- Example scenarios and downloadable CSV/JSON results.
- Modular simulation engine, automated tests and GitHub Actions workflow.

## Run locally

Python 3.11 or 3.12 is recommended. From the project directory:

```bash
python -m venv .venv
```

Windows PowerShell: `.venv\Scripts\Activate.ps1`

macOS/Linux: `source .venv/bin/activate`

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Select an example or edit the input controls and click **Run simulation**. Each tab reflects the active simulation. Editing a preset does not change results until you click Run simulation.

## Deploy on Streamlit Community Cloud

1. Extract this project and upload its contents (including the folders) to a GitHub repository.
2. Open Streamlit Community Cloud and choose the repository and branch.
3. Set the entry point to `app.py`.
4. Deploy. The dependency file is installed automatically.

## Model

For a dry soil mass M (kg), wash ratio R (L/kg), distribution coefficient Kd (L/kg), and incoming contaminant mass T (mg):

- Wash volume V = M × R.
- T = soil contaminant entering stage + contaminant in reused water.
- Linear equilibrium: Csoil = Kd × Cwater.
- Cwater = T / (V + Kd × M).
- Solid contaminant = M × Kd × Cwater.
- Dissolved contaminant = V × Cwater.

The treatment stage captures fraction η of the dissolved contaminant into a residual. Fraction r of the remaining treated water and dissolved contaminant is reclaimed; the remainder exits as liquid discharge. Fresh makeup water is assumed clean. Reclaimed water from one stage is used in the following stage. The final recovered stream remains stored and is **not** counted as freshwater saved during the run.

Water balance: freshwater input = discharged water + final stored water.
Contaminant balance: initial contaminant = residual soil + captured contaminant + discharged contaminant + final stored contaminant.

For N stages the once-through demand is N × V. With constant recovery r the freshwater use is V + (N−1) × V × (1−r). With once-through washing, the final soil concentration is C0 × [Kd/(Kd+R)]^N.

The model conserves mass rather than assuming contaminants disappear. All concentrations are dry-soil mg/kg or water mg/L. No specific chemical is implied.

## Verification example

For 100 kg dry soil at 100 mg/kg, Kd 2 L/kg, R 3 L/kg, one wash, 80% recovery and 75% treatment capture:

| Quantity | Expected |
|---|---:|
| Initial contaminant | 10,000 mg |
| Wash volume | 300 L |
| Residual soil | 40 mg/kg |
| Raw washwater | 20 mg/L |
| Captured contaminant | 4,500 mg |
| Discharged contaminant | 300 mg |
| Stored contaminant | 1,200 mg |
| Freshwater used | 300 L |
| Freshwater saved | 0 L |

Default reference case: 1,000 kg soil, 250 mg/kg, Kd 2 L/kg, R 3 L/kg, four stages, 80% recovery, 95% capture. Gross wash throughput 12,000 L; freshwater demand 4,800 L; avoided freshwater 7,200 L (60%).

Run automated verification and interface smoke tests:

```bash
python -m unittest discover -s tests -v
```

Tests include analytic solutions, limiting cases, invalid input handling, randomized mass and water conservation, interactive preset changes and zero contamination.

## Scope and limitations

This is an educational, equilibrium-based screening calculation rather than a validated predictive model or site remediation design. Presets are synthetic, not experimental soil measurements. It models dissolved extraction only, not physical separation of contaminated fines. It assumes constant linear Kd and treatment efficiency, equilibrium contact, complete solids/liquid separation, no moisture carryover, clean makeup water and no volume loss during treatment. It does not model mixed contaminants, pH, chemical speciation, saturation, reaction kinetics, costs or treatment-specific technology performance. Captured material and liquid discharge may still require management. Site-specific laboratory measurements, engineering assessment and applicable regulatory requirements are necessary before real use.

## References

- US Environmental Protection Agency, *Guide for Conducting Treatability Studies Under CERCLA: Soil Washing*, EPA/540/2-91/020A. https://semspub.epa.gov/work/HQ/175653.pdf
- US Environmental Protection Agency, *Sustainable Futures / P2 Framework Manual*, Chapter 5: Estimating Physical/Chemical and Environmental Fate Properties with EPI Suite, EPA-748-B12-001. https://www.epa.gov/sites/default/files/2015-05/documents/05.pdf

These are background references for soil washing and equilibrium partitioning. SoilLoop's simplified loop model is an independent abstraction, not a method validated by EPA.

## Project structure

```
SoilLoop/
  app.py
  soilloop/
    __init__.py
    model.py
  data/scenarios.csv
  tests/test_model.py
  tests/test_app.py
  .streamlit/config.toml
  .github/workflows/tests.yml
  .gitignore
  requirements.txt
  README.md
```

The `data/reference_result.json` and `data/reference_stages.csv` files contain the reproducible default reference outputs. The final soil concentration is 7.6225024 mg/kg; removal is 96.95099904%, with zero mass and water balance error for this reference case.
