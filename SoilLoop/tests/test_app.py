import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]

class TestApp(unittest.TestCase):
    def setUp(self):
        self.app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=30).run()
        self.assertEqual(len(self.app.exception),0)

    def test_default(self):
        self.assertEqual(self.app.title[0].value,"SoilLoop")
        self.assertEqual(self.app.metric[2].value,"4.80 m³")
        self.assertEqual(self.app.metric[3].value,"60.0%")

    def test_preset_and_submit(self):
        self.app.selectbox[0].select("Once-through").run()
        self.assertEqual(self.app.metric[3].value,"60.0%")
        self.app.button[0].click().run()
        self.assertEqual(len(self.app.exception),0)
        self.assertEqual(self.app.metric[3].value,"0.0%")
        self.assertEqual(self.app.metric[2].value,"12.00 m³")

    def test_zero_contamination(self):
        self.app.number_input(key="initial_mg_kg").set_value(0)
        self.app.button[0].click().run()
        self.assertEqual(len(self.app.exception),0)
        self.assertEqual(self.app.metric[1].value,"N/A")
