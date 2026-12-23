import math
import random
import unittest
from dataclasses import replace

from soilloop import Scenario, simulate, compare, sweep


class TestModel(unittest.TestCase):
    def test_analytical_one_stage(self):
        s = Scenario(soil_kg=100, initial_mg_kg=100, kd_l_kg=2, wash_l_kg=3,
                     stages=1, recovery=.8, treatment=.75)
        r = simulate(s)
        self.assertAlmostEqual(r.final_mg_kg, 40)
        self.assertAlmostEqual(r.removal_pct, 60)
        self.assertAlmostEqual(r.stages[0].raw_water_mg_l, 20)
        self.assertAlmostEqual(r.captured_mg, 4500)
        self.assertAlmostEqual(r.discharge_mg, 300)
        self.assertAlmostEqual(r.stored_mg, 1200)
        self.assertEqual(r.saved_l, 0)
        self.assertEqual(r.freshwater_l, 300)

    def test_once_through_closed_form(self):
        s = replace(Scenario(), recovery=0)
        r = simulate(s)
        expected = s.initial_mg_kg*(s.kd_l_kg/(s.kd_l_kg+s.wash_l_kg))**s.stages
        self.assertAlmostEqual(r.final_mg_kg, expected)
        self.assertEqual(r.freshwater_l, r.gross_wash_l)

    def test_perfect_treatment_same_soil_as_once_through(self):
        s = replace(Scenario(), treatment=1, recovery=1)
        r = simulate(s)
        self.assertAlmostEqual(r.final_mg_kg, simulate(replace(s,recovery=0)).final_mg_kg)
        self.assertAlmostEqual(r.freshwater_l, s.soil_kg*s.wash_l_kg)
        self.assertAlmostEqual(r.savings_pct, 100*(s.stages-1)/s.stages)
        self.assertEqual(r.discharge_l, 0)
        self.assertEqual(r.stored_mg, 0)

    def test_recycling_uncaptured_contaminant(self):
        s = replace(Scenario(), recovery=1,treatment=0)
        r = simulate(s)
        self.assertAlmostEqual(r.final_mg_kg,r.stages[0].soil_mg_kg)
        self.assertEqual(r.captured_mg,0)
        self.assertEqual(r.discharge_mg,0)
        self.assertGreater(r.final_mg_kg,simulate(replace(s,recovery=0)).final_mg_kg)

    def test_zero_affinity(self):
        r = simulate(replace(Scenario(), kd_l_kg=0))
        self.assertEqual(r.final_mg_kg,0)
        self.assertEqual(r.removal_pct,100)

    def test_zero_initial(self):
        r = simulate(replace(Scenario(),initial_mg_kg=0))
        self.assertIsNone(r.removal_pct)
        self.assertTrue(r.meets_target)
        self.assertEqual(r.captured_mg,0)

    def test_reference(self):
        r = simulate(Scenario())
        self.assertAlmostEqual(r.freshwater_l,4800)
        self.assertAlmostEqual(r.saved_l,7200)
        self.assertAlmostEqual(r.savings_pct,60)
        self.assertAlmostEqual(r.discharge_l,2400)
        self.assertAlmostEqual(r.stored_water_l,2400)

    def test_random_conservation(self):
        rng=random.Random(42)
        for _ in range(250):
            s=Scenario(soil_kg=10**rng.uniform(0,5),initial_mg_kg=rng.uniform(0,10000),
                       kd_l_kg=rng.uniform(0,100),wash_l_kg=rng.uniform(.01,50),
                       stages=rng.randint(1,100),recovery=rng.random(),treatment=rng.random())
            r=simulate(s)
            self.assertLessEqual(abs(r.mass_error_mg),max(1e-8,r.initial_mg*1e-12))
            self.assertLessEqual(abs(r.water_error_l),max(1e-8,r.freshwater_l*1e-12))
            self.assertTrue(all(x.soil_mg>=0 and x.recovered_mg>=0 and x.discharge_mg>=0 for x in r.stages))
            self.assertTrue(math.isclose(r.freshwater_l+r.saved_l,r.gross_wash_l,rel_tol=1e-12))
            for i,x in enumerate(r.stages):
                before=r.initial_mg if i==0 else r.stages[i-1].soil_mg
                self.assertTrue(math.isclose(before+x.recycled_input_mg,
                    x.soil_mg+x.captured_mg+x.discharge_mg+x.recovered_mg,rel_tol=1e-12))

    def test_invalid(self):
        for kwargs in [{"soil_kg":0},{"wash_l_kg":0},{"kd_l_kg":-1},{"initial_mg_kg":-1},
                       {"target_mg_kg":-1},{"recovery":1.1},{"treatment":-0.1},{"stages":0},
                       {"stages":1.5},{"stages":101},{"soil_kg":float("nan")},{"recovery":True}]:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    Scenario(**kwargs)

    def test_comparison_and_sweep(self):
        s=Scenario()
        cases=compare(s)
        self.assertEqual(len(cases),3)
        self.assertEqual(cases["Selected recycling"],simulate(s))
        self.assertEqual(len(list(sweep(s))),25)
        self.assertGreater(cases["Once-through"].freshwater_l,cases["Selected recycling"].freshwater_l)

if __name__=="__main__":
    unittest.main()
