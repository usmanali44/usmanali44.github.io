import os
import tempfile
import unittest
from pathlib import Path


class InterfaceTest(unittest.TestCase):
    def test_all_pages_render(self):
        from streamlit.testing.v1 import AppTest
        with tempfile.TemporaryDirectory() as directory:
            os.environ["VERDANT_DATA_DIR"] = directory
            app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=30).run()
            self.assertEqual(len(app.exception), 0)
            for page in ["Orders & staff review", "Knowledge & memory", "Architecture", "Demo & evidence"]:
                app.sidebar.radio[0].set_value(page).run()
                self.assertEqual(len(app.exception), 0, page)


if __name__ == "__main__":
    unittest.main(verbosity=2)
