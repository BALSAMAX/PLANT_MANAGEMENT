from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestRecepcion(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.write({
            "balsa_ancho_bulto": 45.0,
            "balsa_ancho_pago_segunda": 43.0,
            "balsa_descuento_segunda": 25.0,
        })
        cls.proveedor = cls.env["res.partner"].create({
            "name": "Proveedor Balsa Prueba", "balsa_proveedor": True, "balsa_precio_bft": 0.54,
        })
        cls.Recepcion = cls.env["balsamax.recepcion"]
        cls.largo4 = cls.env.ref("balsamax_base.largo_4").id

    def _recepcion(self, guia="SPF-T1", bultos=None):
        bultos = bultos or [
            {"calidad": "primera", "espesor_code": "15", "largo_id": self.largo4, "plantillas": 22.4},
            {"calidad": "segunda", "espesor_code": "20", "largo_id": self.largo4, "plantillas": 10},
            {"calidad": "rechazo", "espesor_code": "10", "largo_id": self.largo4, "plantillas": 5},
        ]
        return self.Recepcion.create({
            "partner_id": self.proveedor.id,
            "guia_spf": guia,
            "bulto_ids": [(0, 0, b) for b in bultos],
        })

    def test_calculo_bft(self):
        rec = self._recepcion()
        primera, segunda, rechazo = rec.bulto_ids.sorted("id")
        # Primera: 22.4 × 1.5 × 4 × 45 / 12 = 504
        self.assertAlmostEqual(primera.bft, 504.0, places=3)
        self.assertAlmostEqual(primera.bft_pagado, 504.0, places=3)
        # Segunda física: 10 × 2 × 4 × 45 / 12 = 300 ; pagada: 10 × 2 × 4 × 43 / 12 × 0.75 = 215
        self.assertAlmostEqual(segunda.bft, 300.0, places=3)
        self.assertAlmostEqual(segunda.bft_pagado, 215.0, places=3)
        # Rechazo: se mide (75) pero no se paga
        self.assertAlmostEqual(rechazo.bft, 75.0, places=3)
        self.assertEqual(rechazo.bft_pagado, 0.0)
        self.assertAlmostEqual(segunda.descuento_bft, 85.0, places=3)
        self.assertAlmostEqual(rec.bft_aceptado, 804.0, places=2)
        self.assertAlmostEqual(rec.bft_pagar, 719.0, places=2)
        self.assertAlmostEqual(rec.pct_descuento, 85.0 / 804.0 * 100, places=2)
        self.assertAlmostEqual(rec.bft_ingreso, 879.0, places=2)
        self.assertAlmostEqual(rec.precio_bft, 0.54)
        self.assertAlmostEqual(rec.monto_total, round(719.0 * 0.54, 2))

    def test_codigos_al_cerrar(self):
        rec = self._recepcion()
        self.assertTrue(all(b.name == "/" for b in rec.bulto_ids))
        rec.action_cerrar_calificacion()
        self.assertEqual(rec.state, "pendiente_factura")
        primera, segunda, rechazo = rec.bulto_ids.sorted("id")
        self.assertEqual(len(primera.name), 6)
        self.assertTrue(primera.name.startswith("15"))
        self.assertTrue(segunda.name.startswith("20"))
        self.assertEqual(rechazo.name, "PNC")

    def test_secuencia_por_espesor(self):
        r1 = self._recepcion(guia="SPF-A")
        r2 = self._recepcion(guia="SPF-B")
        (r1 | r2).action_cerrar_calificacion()
        c1 = r1.bulto_ids.filtered(lambda b: b.espesor_code == "15").name
        c2 = r2.bulto_ids.filtered(lambda b: b.espesor_code == "15").name
        self.assertEqual(int(c2[2:]), int(c1[2:]) + 1)

    def test_cerrar_exige_guia(self):
        rec = self._recepcion(guia=False)
        with self.assertRaises(UserError):
            rec.action_cerrar_calificacion()

    def test_guia_duplicada(self):
        self._recepcion(guia="SPF-DUP")
        with self.assertRaises(ValidationError):
            self._recepcion(guia="SPF-DUP")

    def test_anticipo_y_factura(self):
        rec = self._recepcion()
        rec.anticipo_monto = 100.0
        self.assertAlmostEqual(rec.saldo_pagar, rec.monto_total - 100.0)
        rec.action_cerrar_calificacion()
        rec.action_crear_factura()
        self.assertEqual(rec.state, "pendiente_pago")
        self.assertEqual(rec.factura_id.move_type, "in_invoice")
        self.assertAlmostEqual(rec.factura_id.invoice_line_ids.quantity, rec.bft_pagar, places=2)

    def test_largo_3_pies(self):
        largo3 = self.env.ref("balsamax_base.largo_3").id
        rec = self._recepcion(guia="SPF-L3", bultos=[
            {"calidad": "primera", "espesor_code": "20", "largo_id": largo3, "plantillas": 10},
        ])
        # 10 × 2 × 3 × 45 / 12 = 225
        self.assertAlmostEqual(rec.bulto_ids.bft, 225.0, places=3)

    def test_no_cambiar_bulto_con_codigo(self):
        rec = self._recepcion()
        rec.action_cerrar_calificacion()
        with self.assertRaises(UserError):
            rec.bulto_ids[0].espesor_code = "30"
