"""Exercise the actual Streamlit Python UI without a browser."""
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP=Path(__file__).resolve().parents[1]/"app.py"

class InterfaceTests(unittest.TestCase):
    def test_preset_training_reset_and_diagrams(self):
        app=AppTest.from_file(str(APP),default_timeout=30).run()
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.metric[4].value,"7/7")
        app.button(key="choose_storm").click().run()
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.metric[1].value,"31 min")  # inspector predicted ETA
        train_button=next(b for b in app.button if b.label=="Train 3 rounds")
        train_button.click().run()
        self.assertEqual(len(app.exception),0)
        app.selectbox(key="selected_agent").select("learning").run()
        self.assertEqual(app.metric[0].value,"C")
        self.assertEqual(app.metric[1].value,"34 min")
        next(b for b in app.button if b.label=="Reset learning").click().run()
        self.assertEqual(app.metric[0].value,"B")
        self.assertEqual(len(app.exception),0)

    def test_custom_route_count_closure_and_hierarchy(self):
        app=AppTest.from_file(str(APP),default_timeout=30).run()
        app.number_input(key="route_count").set_value(4).run()
        self.assertEqual(len(app.exception),0)
        for i in range(4):app.checkbox(key=f"r{i}_closed").check()
        app.run()
        self.assertEqual(len(app.exception),0)
        self.assertEqual(app.metric[0].value,"None")
        next(b for b in app.button if b.label=="Next task").click().run()
        next(b for b in app.button if b.label=="Next task").click().run()
        self.assertTrue(next(b for b in app.button if b.label=="Next task").disabled)
        app.button(key="choose_normal").click().run()
        self.assertEqual(app.metric[0].value,"A")
        self.assertEqual(len(app.exception),0)

if __name__=="__main__":unittest.main()
