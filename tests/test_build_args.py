import importlib.machinery
import importlib.util
import unittest

loader = importlib.machinery.SourceFileLoader("print_cards", "print-cards")
spec = importlib.util.spec_from_loader("print_cards", loader)
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)


class TestBuildArgs(unittest.TestCase):
    def test_always_no_scaling(self):
        args = pc.build_args("sheet.pdf")
        self.assertIn("print-scaling=none", args)
        self.assertIn("media=Letter", args)

    def test_odd_tray1_cardstock(self):
        args = pc.build_args("sheet.pdf", page_set="odd",
                             input_slot="Tray1", media_type="Cardstock")
        self.assertIn("page-set=odd", args)
        self.assertIn("InputSlot=Tray1", args)
        self.assertIn("MediaType=Cardstock", args)

    def test_duplex_and_custom_range(self):
        args = pc.build_args("sheet.pdf", sides="two-sided-long-edge",
                             pages="1-4, 7", copies=2, quality=5,
                             color_mode="monochrome")
        self.assertIn("sides=two-sided-long-edge", args)
        # lp splits -o values on spaces, which would silently drop ", 7"
        self.assertIn("page-ranges=1-4,7", args)
        self.assertIn("copies=2", args)
        self.assertIn("cupsPrintQuality=5", args)
        self.assertIn("print-color-mode=monochrome", args)

    def test_file_is_last(self):
        self.assertEqual(pc.build_args("sheet.pdf")[-1], "sheet.pdf")


class FakeConn:
    def __init__(self, **attrs):
        self.attrs = attrs

    def getJobAttributes(self, job_id):
        return self.attrs


class TestJobStatus(unittest.TestCase):
    def status(self, state, **attrs):
        return pc.job_status(7, FakeConn(**{"job-state": state, **attrs}))

    def test_unfinished_states_keep_polling(self):
        for state, word in ((3, "queued"), (4, "held"), (5, "printing"), (6, "stopped")):
            finished, text = self.status(state)
            self.assertFalse(finished)
            self.assertIn(word, text)

    def test_completed_reports_attributes(self):
        finished, text = self.status(9, **{"print-scaling": "none", "page-set": "even"})
        self.assertTrue(finished)
        self.assertTrue(text.startswith("✓"))
        self.assertIn("print-scaling=none", text)
        self.assertIn("page-set=even", text)

    def test_canceled_and_aborted_are_not_success(self):
        for state, word in ((7, "canceled"), (8, "aborted")):
            finished, text = self.status(state)
            self.assertTrue(finished)
            self.assertIn(word, text)
            self.assertNotIn("✓", text)

    def test_lookup_failure_stops_polling(self):
        class Broken:
            def getJobAttributes(self, job_id):
                raise RuntimeError("gone")
        finished, text = pc.job_status(7, Broken())
        self.assertTrue(finished)
        self.assertIn("unavailable", text)


if __name__ == "__main__":
    unittest.main()
