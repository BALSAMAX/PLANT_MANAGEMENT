from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestRecepcion(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.proveedor = cls.env["res.partner"].create(
            {"name": "Proveedor Balsa Prueba", "balsa_proveedor": True}
        )
        cls.otro = cls.env["res.partner"].create(
            {"name": "Otro Proveedor", "balsa_proveedor": True}
        )
        cls.Recepcion = cls.env["balsamax.recepcion"]
        cls.Anticipo = cls.env["balsamax.anticipo"]

    def _recepcion(self, **vals):
        base = {
            "partner_id": self.proveedor.id,
            "guia_spf": "SPF-TEST-%s" % self.Recepcion.search_count([]),
            "bft_primera": 5000.0,
            "bft_segunda": 500.0,
            "precio_primera": 0.56,
            "precio_segunda": 0.30,
        }
        base.update(vals)
        return self.Recepcion.create(base)

    def test_secuencia_y_totales(self):
        rec = self._recepcion()
        self.assertTrue(rec.name.startswith("MV-"))
        self.assertAlmostEqual(rec.bft_total, 5500.0)
        self.assertAlmostEqual(rec.monto_total, 5000 * 0.56 + 500 * 0.30)
        self.assertAlmostEqual(rec.saldo_pagar, rec.monto_total)

    def test_confirmar_exige_guia(self):
        rec = self._recepcion(guia_spf=False)
        with self.assertRaises(UserError):
            rec.action_confirmar()
        rec.guia_spf = "SPF-OK"
        rec.action_confirmar()
        self.assertEqual(rec.state, "confirmado")

    def test_guia_duplicada(self):
        self._recepcion(guia_spf="SPF-DUP")
        with self.assertRaises(ValidationError):
            self._recepcion(guia_spf="SPF-DUP")

    def test_anticipo_aplicado(self):
        anticipo = self.Anticipo.create({"partner_id": self.proveedor.id, "monto": 1000.0})
        anticipo.action_confirmar()
        rec = self._recepcion()
        rec.write({"aplicacion_ids": [(0, 0, {"anticipo_id": anticipo.id, "monto": 600.0})]})
        self.assertAlmostEqual(rec.monto_anticipo, 600.0)
        self.assertAlmostEqual(rec.saldo_pagar, rec.monto_total - 600.0)
        self.assertAlmostEqual(anticipo.saldo, 400.0)

    def test_anticipo_no_excede_saldo(self):
        anticipo = self.Anticipo.create({"partner_id": self.proveedor.id, "monto": 100.0})
        anticipo.action_confirmar()
        rec = self._recepcion()
        with self.assertRaises(ValidationError):
            rec.write({"aplicacion_ids": [(0, 0, {"anticipo_id": anticipo.id, "monto": 150.0})]})

    def test_anticipo_otro_proveedor(self):
        anticipo = self.Anticipo.create({"partner_id": self.otro.id, "monto": 100.0})
        anticipo.action_confirmar()
        rec = self._recepcion()
        with self.assertRaises(ValidationError):
            rec.write({"aplicacion_ids": [(0, 0, {"anticipo_id": anticipo.id, "monto": 50.0})]})

    def test_no_eliminar_confirmado(self):
        rec = self._recepcion()
        rec.action_confirmar()
        with self.assertRaises(UserError):
            rec.unlink()
