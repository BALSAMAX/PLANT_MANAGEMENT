from odoo import fields, models


class BalsamaxCamara(models.Model):
    _inherit = "balsamax.camara"

    carga_ids = fields.One2many("balsamax.carga", "camara_id", string="Cargas")
    carga_activa_id = fields.Many2one(
        "balsamax.carga", string="Carga actual", compute="_compute_carga_activa",
    )
    estado_camara = fields.Selection(
        [("libre", "Libre"), ("cargando", "Cargando"), ("secando", "Secando")],
        string="Estado", compute="_compute_carga_activa",
    )
    bft_actual = fields.Float(string="BFT en cámara", compute="_compute_carga_activa", digits=(16, 2))
    dias_actual = fields.Integer(string="Días en cámara", compute="_compute_carga_activa")
    salida_estimada = fields.Date(string="Salida estimada", compute="_compute_carga_activa")

    def _compute_carga_activa(self):
        Carga = self.env["balsamax.carga"]
        for cam in self:
            carga = Carga.search(
                [("camara_id", "=", cam.id), ("state", "in", ("cargando", "secando"))], limit=1,
            )
            cam.carga_activa_id = carga
            cam.estado_camara = carga.state if carga else "libre"
            cam.bft_actual = carga.bft_real
            cam.dias_actual = carga.dias_en_camara if carga else 0
            cam.salida_estimada = carga.fecha_salida_estimada

    def action_ver_cargas(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("balsamax_secado.balsamax_carga_action")
        action["domain"] = [("camara_id", "=", self.id)]
        action["context"] = {"default_camara_id": self.id}
        return action

    def action_nueva_carga(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "balsamax.carga",
            "view_mode": "form",
            "context": {"default_camara_id": self.id},
        }
