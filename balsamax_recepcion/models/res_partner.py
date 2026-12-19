from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    balsa_recepcion_ids = fields.One2many(
        "balsamax.recepcion", "partner_id", string="Recepciones de madera",
    )
    balsa_recepcion_count = fields.Integer(
        string="N° recepciones", compute="_compute_balsa_totales",
    )
    balsa_bft_recibido = fields.Float(
        string="BFT recibidos", digits=(16, 2), compute="_compute_balsa_totales",
    )
    balsa_saldo_anticipos = fields.Monetary(
        string="Saldo de anticipos", compute="_compute_balsa_totales",
        currency_field="balsa_currency_id",
    )
    balsa_currency_id = fields.Many2one(
        "res.currency", compute="_compute_balsa_totales", string="Moneda balsa",
    )

    def _compute_balsa_totales(self):
        Recepcion = self.env["balsamax.recepcion"]
        Anticipo = self.env["balsamax.anticipo"]
        currency = self.env.company.currency_id
        for partner in self:
            recepciones = Recepcion.search(
                [("partner_id", "=", partner.id), ("state", "!=", "cancelado")]
            )
            anticipos = Anticipo.search(
                [("partner_id", "=", partner.id), ("state", "=", "confirmado")]
            )
            partner.balsa_recepcion_count = len(recepciones)
            partner.balsa_bft_recibido = sum(recepciones.mapped("bft_total"))
            partner.balsa_saldo_anticipos = sum(anticipos.mapped("saldo"))
            partner.balsa_currency_id = currency

    def action_ver_recepciones_balsa(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(
            "balsamax_recepcion.balsamax_recepcion_action"
        )
        action["domain"] = [("partner_id", "=", self.id)]
        action["context"] = {"default_partner_id": self.id}
        return action
