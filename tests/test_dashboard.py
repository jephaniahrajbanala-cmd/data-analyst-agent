"""Dashboard smoke tests. Install requirements-ui.txt to run these tests."""
from pathlib import Path
import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("streamlit") and importlib.util.find_spec("plotly"),
                     "Dashboard dependencies are optional")
class DashboardTests(unittest.TestCase):
    def test_dashboard_and_sql_workbench(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "dashboard.py"), default_timeout=45).run()
        self.assertFalse(app.exception)
        self.assertEqual([t.label for t in app.tabs],
                         ["Dataset overview", "Ask analyst", "SQL workbench", "Evaluation"])
        next(x for x in app.text_area if x.label == "SQLite query").set_value("SELECT COUNT(*) AS n FROM dataset")
        next(x for x in app.button if x.label == "Execute SQL").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["sql_result"]["rows"], [(5000,)])
        next(x for x in app.text_area if x.label == "SQLite query").set_value("DELETE FROM dataset")
        next(x for x in app.button if x.label == "Execute SQL").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.error)

    def test_question_with_mocked_provider(self):
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        from src.agent import AgentResult
        script = str(Path(__file__).resolve().parent.parent / "dashboard.py")
        result = AgentResult("January had 10 and February had 20.",
                             [{"sql": "SELECT month, total FROM dataset",
                               "columns": ["month", "total"], "rows": [("January", 10), ("February", 20)],
                               "truncated": False, "elapsed_ms": 1}],
                             {"prompt_tokens": 5, "completion_tokens": 5}, 10,
                             sql_attempts=1, verification={"status": "matched", "unmatched": []})
        with patch("src.providers.ChatClient"), patch("src.agent.run_agent", return_value=result):
            app = AppTest.from_file(script, default_timeout=45).run()
            next(x for x in app.checkbox if x.label.startswith("Allow sending")).check()
            next(x for x in app.text_area if x.label == "Your question").set_value("Visualize monthly revenue")
            next(x for x in app.button if x.label == "Run analysis").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(len(app.session_state["history"]), 1)
            self.assertTrue(next(x for x in app.checkbox if x.label == "Visualize result").value)


if __name__ == "__main__":
    unittest.main()
