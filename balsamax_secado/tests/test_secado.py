from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSecado(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.write({
            "balsa_ancho_bulto": 45.0, "balsa_ancho_pago_segunda": 43.0, "balsa_descuento_segunda": 25.0,
        })
        cls_largo4 = cls.env.ref("balsamax_base.largo_4").id
        prov = cls.env["res.partner"].create(
            {"name": "Prov Secado", "balsa_proveedor": True, "balsa_precio_bft": 0.55})
        cls.rec = cls.env["balsamax.recepcion"].create({
            "partner_id": prov.id, "guia_spf": "SPF-SEC-1",
            "bulto_ids": [
                (0, 0, {"calidad": "primera", "espesor_code": "15", "largo_id": cls_largo4, "plantillas": 22.4}),
                (0, 0, {"calidad": "primera", "espesor_code": "30", "largo_id": cls_largo4, "plantillas": 16}),
                (0, 0, {"calidad": "segunda", "espesor_code": "20", "largo_id": cls_largo4, "plantillas": 10}),
            ],
        })
        cls.rec.action_cerrar_calificacion()
        cls.camara = cls.env["balsamax.camara"].create(
            {"name": "Cámara prueba", "code": "T99", "tipo": "secado", "capacidad_bft": 30000})
        cls.Carga = cls.env["balsamax.carga"]

    def _codigos(self):
        return " ".join(self.rec.bulto_ids.mapped("name"))

    def test_flujo_completo(self):
        carga = self.Carga.create({"camara_id": self.camara.id})
        self.assertEqual(carga.lote, 1)
        self.assertEqual(carga.name, "T99-1")
        carga.codigos_por_agregar = self._codigos()
        carga.action_agregar_codigos()
        self.assertEqual(carga.etiquetas, 3)
        self.assertAlmostEqual(carga.bft_15, 504.0, places=2)
        self.assertAlmostEqual(carga.bft_30, 720.0, places=2)
        self.assertAlmostEqual(carga.bft_fina, 804.0, places=2)
        self.assertAlmostEqual(carga.bft_gruesa, 720.0, places=2)
        self.assertAlmostEqual(carga.bft_real, 1524.0, places=2)
        self.assertAlmostEqual(carga.bft_pagado, 1439.0, places=2)
        self.assertTrue(all(b.ubicacion == "camara" for b in carga.bulto_ids))
        carga.action_iniciar_secado()
        carga.action_descargar()
        self.assertEqual(carga.state, "seca")
        self.assertTrue(carga.fecha_salida)
        acta = self.env["balsamax.entrega.taller"].create({"recibe": "Jefe de taller", "carga_ids": [(6, 0, carga.ids)]})
        acta.action_confirmar()
        self.assertEqual(carga.state, "entregada")
        self.assertEqual(carga.entrega_id, acta)
        self.assertTrue(all(b.ubicacion == "taller" for b in carga.bulto_ids))

    def test_codigo_inexistente(self):
        carga = self.Carga.create({"camara_id": self.camara.id})
        carga.codigos_por_agregar = "999999"
        with self.assertRaises(UserError):
            carga.action_agregar_codigos()

    def test_bulto_en_dos_cargas(self):
        c1 = self.Carga.create({"camara_id": self.camara.id})
        c1.codigos_por_agregar = self._codigos()
        c1.action_agregar_codigos()
        c1.action_iniciar_secado()
        c1.action_descargar()
        c2 = self.Carga.create({"camara_id": self.camara.id})
        self.assertEqual(c2.lote, 2)
        c2.codigos_por_agregar = self.rec.bulto_ids[0].name
        with self.assertRaises(UserError):
            c2.action_agregar_codigos()

    def test_camara_ocupada(self):
        self.Carga.create({"camara_id": self.camara.id})
        with self.assertRaises(ValidationError):
            self.Carga.create({"camara_id": self.camara.id})
