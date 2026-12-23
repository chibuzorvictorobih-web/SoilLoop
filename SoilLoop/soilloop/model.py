"""Transparent, mass-conserving screening model; all masses in mg, volumes in L."""
from dataclasses import dataclass, asdict, replace
import math
from numbers import Integral, Real

@dataclass(frozen=True)
class Scenario:
    soil_kg: float = 1000.0
    initial_mg_kg: float = 250.0
    kd_l_kg: float = 2.0
    wash_l_kg: float = 3.0
    stages: int = 4
    recovery: float = 0.8
    treatment: float = 0.95
    target_mg_kg: float = 20.0

    def __post_init__(self):
        for name, value in asdict(self).items():
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                raise ValueError(f"{name} must be a finite number")
        if self.soil_kg <= 0 or self.wash_l_kg <= 0:
            raise ValueError("Soil mass and wash ratio must be positive")
        if min(self.initial_mg_kg, self.kd_l_kg, self.target_mg_kg) < 0:
            raise ValueError("Concentrations and Kd cannot be negative")
        if not isinstance(self.stages, Integral) or not 1 <= self.stages <= 100:
            raise ValueError("Stages must be an integer from 1 to 100")
        if not 0 <= self.recovery <= 1 or not 0 <= self.treatment <= 1:
            raise ValueError("Recovery and treatment must be within [0, 1]")
        if not all(math.isfinite(v) for v in (self.soil_kg*self.initial_mg_kg, self.soil_kg*self.wash_l_kg*self.stages, self.soil_kg*self.kd_l_kg)):
            raise ValueError("Input products exceed numeric range")

@dataclass(frozen=True)
class Stage:
    stage: int
    soil_mg_kg: float
    raw_water_mg_l: float
    treated_water_mg_l: float
    freshwater_l: float
    recycled_input_l: float
    recovered_l: float
    discharge_l: float
    soil_mg: float
    captured_mg: float
    discharge_mg: float
    recovered_mg: float
    recycled_input_mg: float
    transferred_mg: float

@dataclass(frozen=True)
class Result:
    scenario: Scenario
    stages: tuple[Stage, ...]
    initial_mg: float
    final_mg_kg: float
    removal_pct: float | None
    freshwater_l: float
    gross_wash_l: float
    saved_l: float
    savings_pct: float
    discharge_l: float
    stored_water_l: float
    residual_soil_mg: float
    captured_mg: float
    discharge_mg: float
    stored_mg: float
    mass_error_mg: float
    water_error_l: float

    @property
    def meets_target(self):
        return self.final_mg_kg <= self.scenario.target_mg_kg

def simulate(s: Scenario) -> Result:
    """Repeated washes of the same dry soil batch with a treated-water loop.

    Complete liquid separation, linear equilibrium, clean makeup water,
    volume-neutral treatment and no contaminant destruction are assumed.
    Final reclaimed water remains in inventory, not credited as reused.
    """
    m = initial = s.soil_kg * s.initial_mg_kg
    v = s.soil_kg * s.wash_l_kg
    # Dimensionless ratio avoids soil-mass dependence and large products.
    fraction_soil = s.kd_l_kg / (s.kd_l_kg + s.wash_l_kg)
    recycled_l = recycled_mg = 0.0
    rows = []
    for i in range(1, s.stages + 1):
        freshwater = v - recycled_l
        total = m + recycled_mg
        soil = total * fraction_soil
        liquid = total - soil
        captured = liquid * s.treatment
        remaining = liquid - captured
        recovered = v * s.recovery
        stored = remaining * s.recovery
        rows.append(Stage(i, soil/s.soil_kg, liquid/v, remaining/v,
                          freshwater, recycled_l, recovered, v-recovered,
                          soil, captured, remaining-stored, stored,
                          recycled_mg, m-soil))
        m, recycled_l, recycled_mg = soil, recovered, stored
    gross = v * s.stages
    fresh = math.fsum(r.freshwater_l for r in rows)
    saved = math.fsum(r.recycled_input_l for r in rows)
    discharge = math.fsum(r.discharge_l for r in rows)
    captured = math.fsum(r.captured_mg for r in rows)
    discharged = math.fsum(r.discharge_mg for r in rows)
    return Result(s, tuple(rows), initial, m/s.soil_kg,
                  100*(1-m/initial) if initial else None,
                  fresh, gross, saved, 100*saved/gross, discharge, recycled_l,
                  m, captured, discharged, recycled_mg,
                  initial-math.fsum([m,captured,discharged,recycled_mg]),
                  fresh-math.fsum([discharge,recycled_l]))

def compare(s: Scenario) -> dict[str, Result]:
    return {
        "Once-through": simulate(replace(s, recovery=0.0)),
        "Selected recycling": simulate(s),
        "High recovery + treatment": simulate(replace(s, recovery=0.95, treatment=0.99)),
    }

def sweep(s: Scenario, recoveries=(0,.25,.5,.75,1), treatments=(0,.25,.5,.75,1)):
    """Independent recovery/treatment grid; rows can be exported directly."""
    for t in treatments:
        for r in recoveries:
            result = simulate(replace(s, recovery=float(r), treatment=float(t)))
            yield {"recovery_pct": 100*r, "treatment_pct": 100*t,
                   "final_mg_kg": result.final_mg_kg, "freshwater_l": result.freshwater_l,
                   "savings_pct": result.savings_pct, "meets_target": result.meets_target}
