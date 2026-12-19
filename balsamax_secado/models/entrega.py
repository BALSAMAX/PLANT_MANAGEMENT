from odoo import api, fields, models
from odoo.exceptions import UserError


class BalsamaxEntregaTaller(models.Model):
    _name = "balsamax.entrega.taller"
    _description = "Acta de entrega de madera seca al taller"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "fecha desc, id desc"

    name = fields.Char(string="N° acta", required=True, readonly=True, copy=False, default="/")
    fecha = fields.Date(string="Fecha de entrega", required=True, default=fields.Date.context_today, tracking=True)
    entrega_por = fields.Many2one(
        "res.users", string="Entrega (secado)", default=lambda self: self.env.user, tracking=True,
    )
    recibe = fields.Char(string="Recibe en taller", required=True, tracking=True)
    company_id = fields.Many2one(
        "res.company", string="Empresa", required=True, default=lambda self: self.env.company,
    )
    carga_ids = fields.Many2many(
        "balsamax.carga", "balsamax_entrega_carga_rel", "entrega_id", "carga_id",
        string="Cargas entregadas",
        domain="[('state', '=', 'seca'), ('company_id', '=', company_id)]",
    )
    state = fields.Selection(
        [("borrador", "Borrador"), ("confirmada", "Confirmada"), ("anulada", "Anulada")],
        string="Estado", default="borrador", required=True, tracking=True, copy=False,
    )
    etiquetas = fields.Integer(string="N° etiquetas", compute="_compute_totales", store=True)
    bft_real = fields.Float(string="BFT real", compute="_compute_totales", store=True, digits=(16, 2))
    bft_pagado = fields.Float(string="BFT pagado", compute="_compute_totales", store=True, digits=(16, 2))
    note = fields.Text(string="Observaciones")

    @api.depends("carga_ids.etiquetas", "carga_ids.bft_real", "carga_ids.bft_pagado")
    def _compute_totales(self):
        for rec in self:
            rec.etiquetas = sum(rec.carga_ids.mapped("etiquetas"))
            rec.bft_real = sum(rec.carga_ids.mapped("bft_real"))
            rec.bft_pagado = sum(rec.carga_ids.mapped("bft_pagado"))

    @api.model_create_multi
    def create(self, vals_list):
        Seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                fecha = fields.Date.to_date(vals.get("fecha")) or fields.Date.context_today(self)
                vals["name"] = Seq.with_context(ir_sequence_date=fecha).next_by_code(
                    "balsamax.entrega.taller") or "/"
        return super().create(vals_list)

    def unlink(self):
        if any(rec.state == "confirmada" for rec in self):
            raise UserError(self.env._("Anule el acta antes de eliminarla."))
        return super().unlink()

    def action_confirmar(self):
        for rec in self.filtered(lambda r: r.state == "borrador"):
            if not rec.carga_ids:
                raise UserError(self.env._("El acta %s no tiene cargas.", rec.name))
            no_secas = rec.carga_ids.filtered(lambda c: c.state != "seca")
            if no_secas:
                raise UserError(self.env._(
                    "Estas cargas no están descargadas o ya fueron entregadas: %s",
                    ", ".join(no_secas.mapped("name")),
                ))
            rec.state = "confirmada"
            rec.carga_ids.write({"state": "entregada"})

    def action_anular(self):
        for rec in self.filtered(lambda r: r.state == "confirmada"):
            rec.carga_ids.filtered(lambda c: c.state == "entregada").write({"state": "seca"})
        self.write({"state": "anulada"})

    def action_borrador(self):
        self.filtered(lambda r: r.state == "anulada").write({"state": "borrador"})
