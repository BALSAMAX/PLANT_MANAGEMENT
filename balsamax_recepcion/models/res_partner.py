from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    balsa_precio_bft = fields.Float(
        string="Precio negociado (USD/BFT)", digits=(16, 4),
        help="Precio por BFT acordado con este proveedor. Se propone en cada recepción.",
    )
    balsa_recepcion_ids = fields.One2many(
        "balsamax.recepcion", "partner_id", string="Recepciones de madera",
    )
    balsa_recepcion_count = fields.Integer(
        string="N° recepciones", compute="_compute_balsa_totales",
    )
    balsa_bft_recibido = fields.Float(
        string="BFT pagables recibidos", digits=(16, 2), compute="_compute_balsa_totales",
    )

    def _compute_balsa_totales(self):
        Recepcion = self.env["balsamax.recepcion"]
        for partner in self:
            recepciones = Recepcion.search(
                [("partner_id", "=", partner.id), ("state", "!=", "cancelado")]
            )
            partner.balsa_recepcion_count = len(recepciones)
            partner.balsa_bft_recibido = sum(recepciones.mapped("bft_pagar"))

    def action_ver_recepciones_balsa(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "balsamax_recepcion.balsamax_recepcion_action"
        )
        action["domain"] = [("partner_id", "=", self.id)]
        action["context"] = {"default_partner_id": self.id}
        return action
