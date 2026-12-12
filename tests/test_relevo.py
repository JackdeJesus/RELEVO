import csv
import unittest
from datetime import UTC, date, datetime
from io import StringIO
from pathlib import Path

from pydantic import ValidationError
from streamlit.testing.v1 import AppTest

from src.core.models import Inventory, Package, Request, Review, Schedule
from src.core.orchestrator import prepare_relay
from src.services.exports import activities_csv, calendar_ics, manual_pdf
from src.services.gemini import GenerationError


class RelevoTests(unittest.TestCase):
    def setUp(self):
        self.request = Request(owner="Ana", delegate="Luis", start=date(2026, 12, 14),
                               end=date(2026, 12, 16), description="Ana revisa el inventario.")
        self.responsibility = dict(title="Revisión " + "á" * 80, instructions="Contar <cajas> & registrar.",
                                   priority="Alta")
        self.activity = dict(self.responsibility, day="2026-12-14", starts="09:00",
                             ends="09:30", dependencies=[])
        self.package = Package(summary="Control de inventario", responsibilities=[self.responsibility],
                               activities=[self.activity, dict(self.activity, day=None),
                                           dict(self.activity, day="2026-12-16", starts=None, ends=None)],
                               warnings=[], pending=["Canal de aviso"])

    def test_invalid_dates_and_required_fields(self):
        for patch in ({"end": date(2026, 12, 13)}, {"owner": " "}, {"description": ""}):
            with self.subTest(patch=patch), self.assertRaises(ValidationError):
                Request.model_validate(self.request.model_dump() | patch)

    def test_pdf(self):
        pdf = manual_pdf(self.request, self.package)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))

    def test_calendar(self):
        calendar = calendar_ics(self.request, self.package)
        self.assertEqual(calendar.count(b"BEGIN:VEVENT"), 2)
        self.assertIn(b"DTSTART:20261214T150000Z\r\n", calendar)
        self.assertIn(b"DTEND:20261214T153000Z\r\n", calendar)
        self.assertIn(b"DTEND;VALUE=DATE:20261217\r\n", calendar)
        self.assertTrue(all(len(line) <= 75 for line in calendar.split(b"\r\n")))
        self.assertIn(self.activity["title"], calendar.replace(b"\r\n ", b"").decode("utf-8"))

    def test_calendar_metadata_escaping_and_unknown_end(self):
        title = r"México: cajas, anaqueles; C:\ruta" + chr(1)
        instructions = "Inventario\r\nLínea siguiente"
        activity = dict(self.activity, title=title, instructions=instructions, ends=None)
        package = self.package.model_copy(update={
            "activities": [Schedule(activities=[activity], pending=[]).activities[0]] * 2,
        })
        data = calendar_ics(self.request, package)
        self.assertTrue(data.startswith(b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:"))
        self.assertTrue(data.endswith(b"END:VCALENDAR\r\n"))
        self.assertFalse(set(data.replace(b"\r\n", b"")) & {10, 13})
        lines = data.replace(b"\r\n ", b"").decode("utf-8").split("\r\n")
        self.assertEqual(lines.count("BEGIN:VEVENT"), 2)
        self.assertEqual(lines.count("END:VEVENT"), 2)
        self.assertEqual(len({line for line in lines if line.startswith("UID:")}), 2)
        stamps = [line.split(":", 1)[1] for line in lines if line.startswith("DTSTAMP:")]
        self.assertEqual(len(stamps), 2)
        for stamp in stamps:
            parsed = datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
            self.assertLess(abs((datetime.now(UTC) - parsed).total_seconds()), 10)
        self.assertIn(r"SUMMARY:México: cajas\, anaqueles\; C:\\ruta", lines)
        self.assertTrue(any(r"Inventario\nLínea siguiente" in line for line in lines))
        self.assertIn("DTSTART:20261214T150000Z", lines)
        self.assertFalse(any(line.startswith(("DTEND", "DURATION")) for line in lines))

    def test_calendar_uses_historical_mexico_city_offsets(self):
        activity = dict(self.activity, day="2021-07-15", starts="09:00:01", ends=None)
        package = self.package.model_copy(update={
            "activities": Schedule(activities=[activity], pending=[]).activities,
        })
        self.assertIn(b"DTSTART:20210715T140001Z\r\n", calendar_ics(self.request, package))
        undated = package.activities[0].model_copy(update={"day": None})
        self.assertEqual(calendar_ics(self.request, package.model_copy(update={"activities": [undated]})), b"")

    def test_csv_download_includes_undated_activities(self):
        activity = self.package.activities[0].model_copy(update={"title": "=2+2", "instructions": 'Línea, "uno"\nDos'})
        package = self.package.model_copy(update={"activities": [activity, *self.package.activities[1:]]})
        csv_bytes = activities_csv(package)
        self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
        rows = list(csv.DictReader(StringIO(csv_bytes.decode("utf-8-sig"), newline="")))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["Actividad"], "'=2+2")
        self.assertEqual(rows[0]["Instrucciones"], activity.instructions)
        self.assertEqual(rows[0]["Zona horaria"], "America/Mexico_City")
        self.assertEqual(rows[1]["Fecha"], "")
        self.assertEqual(rows[2]["Fin"], "")
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        app.session_state["relay"] = (
            self.request, package, manual_pdf(self.request, package),
            calendar_ics(self.request, package), "export-test",
        )
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("Descargar actividades CSV", [button.label for button in app.get("download_button")])

    def test_agents_pass_validated_results_in_order(self):
        expected = [Inventory, Schedule, Review, Package]
        names = ["Organizador", "Planificador", "Verificador", "Productor"]
        results = [
            Inventory(responsibilities=[self.responsibility], pending=[]),
            Schedule(activities=[self.activity], pending=[]),
            Review(warnings=[], pending=[]),
            self.package,
        ]
        events = []
        calls = []

        def generate(instructions, context, schema, *, agent):
            idx = len(calls)
            self.assertIs(schema, expected[idx])
            self.assertEqual(agent, names[idx])
            self.assertNotIn("owner", context)
            self.assertNotIn("Ana", context["description"])
            for previous, name in enumerate(names[:idx]):
                self.assertEqual(context[name], results[previous].model_dump(mode="json"))
            calls.append(schema)
            return results[idx]

        self.assertIs(prepare_relay(self.request, generate, lambda *args: events.append(args)), self.package)
        self.assertEqual(calls, expected)
        self.assertEqual(events, [(i, name, done) for i, name in enumerate(names, 1) for done in (False, True)])

    def test_agent_failure_does_not_mark_complete(self):
        events = []

        def generate(*args, **kwargs):
            raise GenerationError("Cuota agotada")

        with self.assertRaises(GenerationError):
            prepare_relay(self.request, generate, lambda *args: events.append(args))
        self.assertEqual(events, [(1, "Organizador", False)])

    def test_resume_keeps_completed_agents(self):
        inventory = Inventory(responsibilities=[self.responsibility], pending=[])
        checkpoint = {"Organizador": inventory}
        seen = []

        def generate(instructions, context, schema, *, agent):
            seen.append(agent)
            self.assertEqual(context["Organizador"], inventory.model_dump(mode="json"))
            if agent == "Planificador":
                return Schedule(activities=[self.activity], pending=[])
            raise GenerationError("Cuota agotada")

        with self.assertRaises(GenerationError):
            prepare_relay(self.request, generate, lambda *args: None, checkpoint)
        self.assertEqual(seen, ["Planificador", "Verificador"])
        self.assertEqual(list(checkpoint), ["Organizador", "Planificador"])

    def test_invalid_clock_has_specific_error_codes(self):
        for start, end, code in (
            ("09:00:00Z", "09:30", "local_time_required"),
            ("23:00", "01:00", "invalid_time_range"),
        ):
            with self.subTest(code=code), self.assertRaises(ValidationError) as error:
                Schedule(activities=[dict(self.activity, starts=start, ends=end)], pending=[])
            self.assertEqual(error.exception.errors()[0]["type"], code)

    def test_streamlit_required_fields(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
        self.assertFalse(app.exception)
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertIn("Completa ambos nombres", app.error[0].value)
