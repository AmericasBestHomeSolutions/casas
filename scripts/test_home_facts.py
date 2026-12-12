"""Schema for data/home-facts.json and the static buyer blocks."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import listing_facts  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = {"furnace", "plumbing", "electrical", "roof", "foundation"}
AS_IS = (
    "Todas las casas se venden tal como están, necesitan algo de trabajo y tienen el precio "
    "de acuerdo con eso. Las reparaciones corren por cuenta del comprador. Recorra la casa antes de firmar."
)


class HomeFacts(unittest.TestCase):
    def test_schema_and_reported_only(self):
        data = json.loads((ROOT / "data" / "home-facts.json").read_text(encoding="utf-8"))
        self.assertEqual(data["version"], 1)
        self.assertIsInstance(data["homes"], dict)
        self.assertTrue(data["homes"])
        for hid, row in data["homes"].items():
            self.assertIn("condition", row)
            self.assertIn("fit", row)
            terms = row.get("terms") or {}
            for key in ("rate", "monthly_covers", "deed_transfer", "cash_before_keys"):
                self.assertNotIn(key, terms)
            for name, cond in row["condition"].items():
                self.assertIn(name, SYSTEMS)
                self.assertEqual(cond["status"], "reported")
                self.assertTrue(cond["en"].strip())
                self.assertTrue(cond["es"].strip())
                self.assertEqual(cond["source"], "listing note")
                self.assertNotIn("status", {"verified"})  # never seeded as verified
                self.assertNotEqual(cond["status"], "verified")

    def test_blocks_use_unknown_and_exact_as_is(self):
        home = {
            "id": "springfield-il-2949-foxbridge",
            "address": "2949 Foxbridge Rd",
            "city": "Springfield",
            "state": "IL",
            "beds": 3,
            "baths": 1,
            "sqft": "1100",
            "status": "Available",
            "monthlyPayment": 892,
            "moveIn": 3000,
            "lockedPrice": 89000,
            "termText": "Financiamiento del dueño a 30 años (contrato de compraventa)",
            "features": {"backyard": "yes", "garage": "yes"},
        }
        home["_down_text"] = "$3,000"
        home["_monthly_text"] = "$892"
        home["_price_text"] = "$90,000"
        html = listing_facts.eval_html(home, listing_facts.load(ROOT), "es")
        self.assertIn("Enganche para mudarse", html)
        self.assertIn("$3,000", html)
        self.assertIn("3 días después de firmar para cambiar de opinión", html)
        self.assertNotIn("declaraciones de impuestos", html)
        self.assertNotIn("talones de pago", html)
        self.assertNotIn("revisión de crédito", html)
        self.assertNotIn("Tasa de interés", html)
        self.assertNotIn("Costos de cierre", html)
        self.assertNotIn("$0", html)

    def test_reported_quote_is_spanish(self):
        home = {
            "id": "decatur-il-2132-church",
            "status": "Available",
            "monthlyPayment": 850,
            "moveIn": 2500,
            "lockedPrice": 70000,
            "termText": "Financiamiento del dueño a 30 años (contrato de compraventa)",
            "beds": 2,
            "baths": 1,
        }
        home["_down_text"] = "$2,500"
        home["_monthly_text"] = "$850"
        home["_price_text"] = "$70,000"
        html = listing_facts.eval_html(home, listing_facts.load(ROOT), "es")
        self.assertIn("El vendedor informa", html)
        self.assertNotIn("Verified", html)

    def test_prune_drops_a_home_that_left_the_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "homes.js").write_text(
                'const HOMES = [\n  {\n    id: "keep-il-1-main",\n    address: "1 Main St",\n  },\n];\n'
                'const SOLD_CARDS = [\n];\n',
                encoding="utf-8",
            )
            doc = {
                "version": 1,
                "updated": "2026-11-25",
                "homes": {
                    "keep-il-1-main": {"condition": {}, "fit": {}},
                    "gone-mo-2-oak": {"condition": {}, "fit": {}},
                },
            }
            path = root / "data" / "home-facts.json"
            path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            before = path.read_bytes()
            self.assertEqual(listing_facts.prune_unlisted(root), ["gone-mo-2-oak"])
            left = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(list(left["homes"]), ["keep-il-1-main"])
            unchanged = path.read_bytes()
            self.assertEqual(listing_facts.prune_unlisted(root), [])
            self.assertEqual(path.read_bytes(), unchanged)
            # A catalog we cannot read is not a reason to wipe the file.
            (root / "homes.js").write_text("const HOMES = [\n];\n", encoding="utf-8")
            kept = path.read_bytes()
            self.assertEqual(listing_facts.prune_unlisted(root), [])
            self.assertEqual(path.read_bytes(), kept)
            self.assertNotEqual(kept, before)


class Placeholders(unittest.TestCase):
    def test_hidden_without_preview(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="joe-ph" hidden', index)
        self.assertIn("data-preview", index)
        self.assertIn("Joseph Hernandez", index)
        self.assertIn("Director Ejecutivo", index)
        about = (ROOT / "nosotros.html").read_text(encoding="utf-8")
        self.assertIn("joe-headshot-600.webp", about)
        self.assertNotIn("joe-headshot-600.webp", index)
        self.assertIn('loading="lazy"', index)
        self.assertNotIn("Gerente", index)
        self.assertIn("Logan, Decatur", index)
        # The reveal rule is gated on the preview attribute.
        css = (ROOT / "site.css").read_text(encoding="utf-8")
        self.assertIn('html[data-preview="1"] .joe-ph', css)
        self.assertIn(".joe-ph[hidden]", css)


if __name__ == "__main__":
    unittest.main()
