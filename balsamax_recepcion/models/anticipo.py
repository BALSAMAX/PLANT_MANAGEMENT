from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class BalsamaxAnticipo(models.Model):
    _name = "balsamax.anticipo"
    _description = "Anticipo a proveedor de balsa"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "fecha desc, id desc"

    name = fields.Char(string="Número", required=True, readonly=True, copy=False, default="/")
    fecha = fields.Date(string="Fecha", required=True, default=fields.Date.context_today, tracking=True)
    partner_id = fields.Many2one(
        "res.partner", string="Proveedor", required=True, tracking=True,
        domain="[('balsa_proveedor', '=', True)]",
    )
    company_id = fields.Many2one(
        "res.company", string="Empresa", required=True, default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(related="company_id.currency_id", string="Moneda")
    monto = fields.Monetary(string="Monto entregado", required=True, tracking=True)
    referencia = fields.Char(string="Referencia bancaria", tracking=True)
    aplicacion_ids = fields.One2many(
        "balsamax.anticipo.aplicacion", "anticipo_id", string="Aplicado en",
    )
    monto_aplicado = fields.Monetary(
        string="Aplicado", compute="_compute_saldo", store=True,
    )
    saldo = fields.Monetary(string="Saldo por aplicar", compute="_compute_saldo", store=True)
    state = fields.Selection(
        [("borrador", "Borrador"), ("confirmado", "Confirmado"), ("cancelado", "Cancelado")],
        string="Estado", default="borrador", required=True, tracking=True, copy=False,
    )
    note = fields.Text(string="Observaciones")

    @api.depends("monto", "aplicacion_ids.monto")
    def _compute_saldo(self):
        for rec in self:
            rec.monto_aplicado = sum(rec.aplicacion_ids.mapped("monto"))
            rec.saldo = rec.monto - rec.monto_aplicado

    @api.constrains("monto")
    def _check_monto(self):
        for rec in self:
            if rec.monto <= 0:
                raise ValidationError(self.env._("El monto del anticipo debe ser mayor que cero."))

    @api.constrains("monto", "monto_aplicado")
    def _check_saldo(self):
        for rec in self:
            if rec.currency_id.compare_amounts(rec.monto_aplicado, rec.monto) > 0:
                raise ValidationError(
                    self.env._("Lo aplicado supera el monto del anticipo %s.", rec.name)
                )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                vals["name"] = self.env["ir.sequence"].next_by_code("balsamax.anticipo") or "/"
        return super().create(vals_list)

    def unlink(self):
        if any(rec.state != "borrador" for rec in self):
            raise UserError(self.env._("Solo se pueden eliminar anticipos en borrador."))
        return super().unlink()

    def action_confirmar(self):
        self.filtered(lambda r: r.state == "borrador").write({"state": "confirmado"})

    def action_cancelar(self):
        if self.aplicacion_ids:
            raise UserError(
                self.env._("No se puede cancelar un anticipo que ya fue aplicado a recepciones.")
            )
        self.write({"state": "cancelado"})

    def action_volver_borrador(self):
        self.filtered(lambda r: r.state == "cancelado").write({"state": "borrador"})


class BalsamaxAnticipoAplicacion(models.Model):
    _name = "balsamax.anticipo.aplicacion"
    _description = "Aplicación de anticipo a recepción"

    recepcion_id = fields.Many2one(
        "balsamax.recepcion", string="Recepción", required=True, ondelete="cascade", index=True,
    )
    anticipo_id = fields.Many2one(
        "balsamax.anticipo", string="Anticipo", required=True, ondelete="restrict", index=True,
    )
    partner_id = fields.Many2one(related="recepcion_id.partner_id", string="Proveedor")
    fecha_recepcion = fields.Date(related="recepcion_id.fecha", string="Fecha recepción")
    currency_id = fields.Many2one(related="recepcion_id.currency_id", string="Moneda")
    saldo_anticipo = fields.Monetary(related="anticipo_id.saldo", string="Saldo del anticipo")
    monto = fields.Monetary(string="Monto aplicado", required=True)

    @api.constrains("monto", "anticipo_id", "recepcion_id")
    def _check_aplicacion(self):
        for rec in self:
            if rec.monto <= 0:
                raise ValidationError(self.env._("El monto aplicado debe ser mayor que cero."))
            if rec.anticipo_id.partner_id != rec.recepcion_id.partner_id:
                raise ValidationError(
                    self.env._("El anticipo %s es de otro proveedor.", rec.anticipo_id.name)
                )
            if rec.anticipo_id.state != "confirmado":
                raise ValidationError(
                    self.env._("El anticipo %s no está confirmado.", rec.anticipo_id.name)
                )
            anticipo = rec.anticipo_id
            if anticipo.currency_id.compare_amounts(anticipo.monto_aplicado, anticipo.monto) > 0:
                raise ValidationError(
                    self.env._(
                        "El anticipo %(ant)s no tiene saldo suficiente (saldo: %(saldo).2f).",
                        ant=anticipo.name, saldo=anticipo.monto - (anticipo.monto_aplicado - rec.monto),
                    )
                )
            recepcion = rec.recepcion_id
            if recepcion.currency_id.compare_amounts(recepcion.monto_anticipo, recepcion.monto_total) > 0:
                raise ValidationError(
                    self.env._(
                        "Los anticipos aplicados al lote %s superan el valor de la recepción.",
                        recepcion.name,
                    )
                )
