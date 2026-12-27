import importlib.machinery
import importlib.util
import os
import shutil
import tempfile
import unittest
from unittest import mock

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
                             pages="1-4, 7", copies=2, quality="High",
                             color_mode="monochrome")
        self.assertIn("sides=two-sided-long-edge", args)
        # lp splits -o values on spaces, which would silently drop ", 7"
        self.assertIn("page-ranges=1-4,7", args)
        self.assertIn("copies=2", args)
        self.assertIn("cupsPrintQuality=High", args)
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


class TestPageSelection(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(pc.selected_pages(4), {1, 2, 3, 4})
        self.assertEqual(pc.selected_pages(5, page_set="odd"), {1, 3, 5})
        self.assertEqual(pc.selected_pages(5, page_set="even"), {2, 4})
        self.assertEqual(pc.selected_pages(9, pages="1-3, 7, 9-"), {1, 2, 3, 7, 9})

    def test_unreadable_range_means_every_page(self):
        self.assertEqual(pc.selected_pages(3, pages="x"), {1, 2, 3})


class TestPreflight(unittest.TestCase):
    MIXED = ("Pages:           3\n"
             "Page    1 size:  612 x 792 pts (letter)\nPage    1 rot:   0\n"
             "Page    2 size:  792 x 612 pts (letter)\nPage    2 rot:   0\n"
             "Page    3 size:  595.28 x 841.89 pts (A4)\nPage    3 rot:   0\n")

    def check(self, **kw):
        with mock.patch.object(pc.subprocess, "run",
                               return_value=mock.Mock(stdout=self.MIXED)):
            return pc.preflight("sheet.pdf", **kw)

    def test_later_page_of_wrong_size_is_caught(self):
        ok, msg = self.check()
        self.assertFalse(ok)
        self.assertIn("page 3", msg.lower())
        self.assertIn("595.28", msg)

    def test_only_pages_being_printed_count(self):
        self.assertTrue(self.check(page_set="even")[0])
        self.assertTrue(self.check(pages="1-2")[0])
        self.assertFalse(self.check(page_set="odd")[0])

    def test_a4(self):
        self.assertTrue(self.check(pages="3", paper="A4")[0])
        ok, msg = self.check(pages="3")
        self.assertFalse(ok)
        self.assertIn("A4", msg)
        self.assertIn("Letter", msg)

    def test_empty_selection_is_refused(self):
        ok, msg = self.check(pages="8-9")
        self.assertFalse(ok)
        self.assertIn("No pages", msg)


class TestRepeatKey(unittest.TestCase):
    def test_same_file_and_pages_match(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "a.pdf")
            open(f, "w").close()
            even = pc.repeat_key(f, page_set="even", copies=1)
            self.assertEqual(even, pc.repeat_key(f, page_set="even", copies=2))
            self.assertNotEqual(even, pc.repeat_key(f, page_set="odd"))
            self.assertEqual(pc.repeat_key(f, pages="1-4, 7"),
                             pc.repeat_key(f, pages="1-4,7"))
            os.utime(f, (1, 1))  # a re-exported file is a different print
            self.assertNotEqual(even, pc.repeat_key(f, page_set="even"))


class TestSheetCount(unittest.TestCase):
    def test_one_sided(self):
        self.assertEqual(pc.sheet_count(12, page_set="odd"), 6)
        self.assertEqual(pc.sheet_count(5, page_set="odd"), 3)
        self.assertEqual(pc.sheet_count(5, page_set="even"), 2)
        self.assertEqual(pc.sheet_count(12, pages="1-4, 7", copies=2), 10)

    def test_duplex_uses_both_sides(self):
        self.assertEqual(pc.sheet_count(5, sides="two-sided-long-edge", copies=2), 6)

    def test_unknown_length(self):
        self.assertIsNone(pc.sheet_count(0, page_set="odd"))

    def test_count_shows_in_job_line(self):
        _, text = pc.job_status(7, FakeConn(**{"job-state": 3}), "fronts, 6 sheets")
        self.assertEqual(text, "… Job 7 (fronts, 6 sheets): queued")


class TestSettings(unittest.TestCase):
    def test_round_trip_and_bad_file(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": d}):
            self.assertEqual(pc.load_settings(), {})
            pc.save_settings({"tray": "Tray2"})
            self.assertEqual(pc.load_settings(), {"tray": "Tray2"})
            for junk in ("{broken", "[1]"):
                with open(pc.settings_path(), "w") as f:
                    f.write(junk)
                self.assertEqual(pc.load_settings(), {})


class TestPrinters(unittest.TestCase):
    def test_printer_goes_to_lp(self):
        args = pc.build_args("a.pdf", printer="Office")
        self.assertEqual(args[:3], ["lp", "-d", "Office"])
        self.assertNotIn("-d", pc.build_args("a.pdf"))

    def test_find_printers(self):
        out = {"-e": "Office\nHome_HP\n", "-d": "system default destination: Home_HP\n"}
        with mock.patch.object(pc.subprocess, "run", side_effect=lambda cmd, **_:
                               mock.Mock(stdout=out[cmd[1]])):
            self.assertEqual(pc.find_printers(), (["Office", "Home_HP"], "Home_HP"))

    def test_find_printers_without_any(self):
        out = {"-e": "", "-d": "no system default destination\n"}
        with mock.patch.object(pc.subprocess, "run", side_effect=lambda cmd, **_:
                               mock.Mock(stdout=out[cmd[1]])):
            self.assertEqual(pc.find_printers(), ([], None))
        with mock.patch.object(pc.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(pc.find_printers(), ([], None))

    def test_preferred_printer_order(self):
        with mock.patch.dict(os.environ, clear=True):
            self.assertIsNone(pc.preferred_printer({}))
            self.assertEqual(pc.preferred_printer({"printer": "Saved"}), "Saved")
            os.environ["SILHOUETTE_PRINTER"] = "Old"
            self.assertEqual(pc.preferred_printer({"printer": "Saved"}), "Old")
            os.environ["PRINT_CARDS_PRINTER"] = "New"
            self.assertEqual(pc.preferred_printer({"printer": "Saved"}), "New")

    def test_other_printer_is_not_a_repeat(self):
        self.assertNotEqual(pc.repeat_key(__file__, printer="A"),
                            pc.repeat_key(__file__, printer="B"))


class TestPaper(unittest.TestCase):
    def test_paper_goes_to_lp(self):
        self.assertIn("media=A4", pc.build_args("a.pdf", paper="A4"))

    def test_names(self):
        self.assertEqual(pc.paper_name(612, 792), "Letter")
        self.assertEqual(pc.paper_name(842, 595), "A4")  # rounded, landscape
        self.assertIsNone(pc.paper_name(500, 500))


class TestPrinterOptions(unittest.TestCase):
    def test_reads_choices_with_labels(self):
        option = mock.Mock(defchoice="Tray2", choices=[
            {"choice": "Tray1", "text": "Tray 1"}, {"choice": "Tray2", "text": ""}])
        ppd = mock.Mock(findOption=lambda key: option if key == "InputSlot" else None)
        got = pc.read_options(ppd)
        self.assertEqual(got["tray"], [("Tray1", "Tray 1"), ("Tray2", "Tray2")])
        self.assertEqual(got["media"], [])
        self.assertIsNone(got["paper"])


class TestSleepingQueue(unittest.TestCase):
    LISTING = ("PageSize/Media Size: A4 *Letter\nInputSlot/Media Source: Tray1 *Auto\n"
               "MediaType/Media Type: *Stationery Cardstock\n"
               "cupsPrintQuality/cupsPrintQuality: Draft *Normal High\n")

    def test_queue_is_woken_before_reading(self):
        calls = []
        fake = mock.MagicMock()
        fake.Connection.return_value.getPPD.side_effect = \
            lambda name: calls.append("getPPD") or "/nonexistent"
        with mock.patch.dict("sys.modules", cups=fake), \
                mock.patch.object(pc.os, "unlink"), \
                mock.patch.object(pc.subprocess, "run", side_effect=lambda cmd, **_:
                                  calls.append(cmd[0]) or mock.Mock(stdout=self.LISTING)):
            pc.printer_options("HP")
        self.assertEqual(calls, ["lpoptions", "getPPD"])

    def options_without_ppd(self, listing):
        fake = mock.MagicMock()
        fake.Connection.return_value.getPPD.side_effect = RuntimeError("no such printer")
        with mock.patch.dict("sys.modules", cups=fake), \
                mock.patch.object(pc.subprocess, "run",
                                  return_value=mock.Mock(stdout=listing)):
            return pc.printer_options("HP")

    def test_listing_is_enough_without_labels(self):
        got = self.options_without_ppd(self.LISTING)
        self.assertEqual(got["tray"], [("Tray1", "Tray1"), ("Auto", "Auto")])
        self.assertEqual(got["quality"][-1], ("High", "High"))
        self.assertEqual(got["paper"], "Letter")

    def test_nothing_readable(self):
        self.assertIsNone(self.options_without_ppd(""))


class TestTestPage(unittest.TestCase):
    def test_page_is_exact(self):
        for paper in ("Letter", "A4"):
            with tempfile.TemporaryDirectory() as d:
                f = os.path.join(d, "t.pdf")
                pc.write_test_page(f, paper)
                with open(f, "rb") as fh:
                    data = fh.read()
                self.assertIn(b"141.732", data)  # 50 mm in points
                if shutil.which("pdfinfo"):
                    self.assertTrue(pc.preflight(f, paper=paper)[0])


if __name__ == "__main__":
    unittest.main()
