from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class BalsamaxRecepcion(models.Model):
    _name = "balsamax.recepcion"
    _description = "Recepción de madera verde"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "fecha desc, id desc"

    name = fields.Char(
        string="Lote MV", required=True, readonly=True, copy=False, default="/",
        tracking=True,
        help="Código de lote que identifica esta madera en secado, taller y exportación.",
    )
    fecha = fields.Date(
        string="Fecha de recepción", required=True, default=fields.Date.context_today,
        tracking=True,
    )
    partner_id = fields.Many2one(
        "res.partner", string="Proveedor", required=True, tracking=True,
        domain="[('balsa_proveedor', '=', True)]",
    )
    guia_spf = fields.Char(
        string="N° guía de movilización (SPF)", tracking=True, copy=False,
        help="Número de la guía de movilización emitida en el SPF del MAG.",
    )
    placa = fields.Char(string="Placa del vehículo")
    chofer = fields.Char(string="Chofer")
    recibido_por = fields.Many2one(
        "res.users", string="Recibido por", default=lambda self: self.env.user,
    )

    bft_primera = fields.Float(string="BFT primera", digits=(16, 2), tracking=True)
    bft_segunda = fields.Float(string="BFT segunda", digits=(16, 2), tracking=True)
    bft_total = fields.Float(
        string="BFT total", digits=(16, 2), compute="_compute_totales", store=True,
    )
    precio_primera = fields.Float(
        string="Precio primera (USD/BFT)", digits=(16, 4), tracking=True,
    )
    precio_segunda = fields.Float(
        string="Precio segunda (USD/BFT)", digits=(16, 4), tracking=True,
    )

    company_id = fields.Many2one(
        "res.company", string="Empresa", required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(related="company_id.currency_id", string="Moneda")
    monto_primera = fields.Monetary(
        string="Valor primera", compute="_compute_totales", store=True,
    )
    monto_segunda = fields.Monetary(
        string="Valor segunda", compute="_compute_totales", store=True,
    )
    monto_total = fields.Monetary(
        string="Valor total", compute="_compute_totales", store=True, tracking=True,
    )
    precio_promedio = fields.Float(
        string="Precio promedio (USD/BFT)", digits=(16, 4),
        compute="_compute_totales", store=True, aggregator="avg",
    )

    aplicacion_ids = fields.One2many(
        "balsamax.anticipo.aplicacion", "recepcion_id", string="Anticipos aplicados",
    )
    monto_anticipo = fields.Monetary(
        string="Anticipos aplicados", compute="_compute_saldo", store=True,
    )
    saldo_pagar = fields.Monetary(
        string="Saldo a pagar", compute="_compute_saldo", store=True, tracking=True,
    )

    state = fields.Selection(
        [
            ("borrador", "Borrador"),
            ("confirmado", "Confirmado"),
            ("pagado", "Pagado"),
            ("cancelado", "Cancelado"),
        ],
        string="Estado", default="borrador", required=True, tracking=True, copy=False,
    )
    fecha_pago = fields.Date(string="Fecha de pago", copy=False, tracking=True)
    referencia_pago = fields.Char(
        string="Referencia de pago", copy=False, tracking=True,
        help="N° de transferencia o comprobante bancario.",
    )
    note = fields.Text(string="Observaciones")

    # ------------------------------------------------------------------
    # Cálculos
    # ------------------------------------------------------------------
    @api.depends("bft_primera", "bft_segunda", "precio_primera", "precio_segunda")
    def _compute_totales(self):
        for rec in self:
            rec.bft_total = rec.bft_primera + rec.bft_segunda
            rec.monto_primera = rec.bft_primera * rec.precio_primera
            rec.monto_segunda = rec.bft_segunda * rec.precio_segunda
            rec.monto_total = rec.monto_primera + rec.monto_segunda
            rec.precio_promedio = rec.monto_total / rec.bft_total if rec.bft_total else 0.0

    @api.depends("monto_total", "aplicacion_ids.monto")
    def _compute_saldo(self):
        for rec in self:
            rec.monto_anticipo = sum(rec.aplicacion_ids.mapped("monto"))
            rec.saldo_pagar = rec.monto_total - rec.monto_anticipo

    # ------------------------------------------------------------------
    # Validaciones
    # ------------------------------------------------------------------
    @api.constrains("bft_primera", "bft_segunda", "precio_primera", "precio_segunda")
    def _check_valores_positivos(self):
        for rec in self:
            if min(rec.bft_primera, rec.bft_segunda, rec.precio_primera, rec.precio_segunda) < 0:
                raise ValidationError(
                    self.env._("Los BFT y los precios no pueden ser negativos (lote %s).", rec.name)
                )

    @api.constrains("guia_spf", "company_id", "state")
    def _check_guia_unica(self):
        for rec in self.filtered(lambda r: r.guia_spf and r.state != "cancelado"):
            dup = self.search(
                [
                    ("id", "!=", rec.id),
                    ("guia_spf", "=", rec.guia_spf),
                    ("company_id", "=", rec.company_id.id),
                    ("state", "!=", "cancelado"),
                ],
                limit=1,
            )
            if dup:
                raise ValidationError(
                    self.env._(
                        "La guía SPF %(guia)s ya está registrada en el lote %(lote)s.",
                        guia=rec.guia_spf, lote=dup.name,
                    )
                )

    @api.constrains("monto_anticipo", "monto_total")
    def _check_anticipo_no_excede(self):
        for rec in self:
            if rec.currency_id.compare_amounts(rec.monto_anticipo, rec.monto_total) > 0:
                raise ValidationError(
                    self.env._(
                        "Los anticipos aplicados al lote %s superan el valor de la recepción.",
                        rec.name,
                    )
                )

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                vals["name"] = self.env["ir.sequence"].next_by_code("balsamax.recepcion") or "/"
        return super().create(vals_list)

    def unlink(self):
        if any(rec.state not in ("borrador", "cancelado") for rec in self):
            raise UserError(
                self.env._("Solo se pueden eliminar recepciones en borrador o canceladas.")
            )
        return super().unlink()

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def action_confirmar(self):
        for rec in self:
            if rec.state != "borrador":
                continue
            faltantes = []
            if not rec.guia_spf:
                faltantes.append(self.env._("guía SPF"))
            if rec.bft_total <= 0:
                faltantes.append(self.env._("BFT recibidos"))
            if rec.bft_primera and not rec.precio_primera:
                faltantes.append(self.env._("precio de primera"))
            if rec.bft_segunda and not rec.precio_segunda:
                faltantes.append(self.env._("precio de segunda"))
            if faltantes:
                raise UserError(
                    self.env._(
                        "No se puede confirmar el lote %(lote)s. Falta: %(faltan)s.",
                        lote=rec.name, faltan=", ".join(faltantes),
                    )
                )
            rec.state = "confirmado"

    def action_marcar_pagado(self):
        if not self.env.user.has_group("balsamax_base.group_balsamax_manager"):
            raise UserError(self.env._("Solo el jefe de planta puede marcar recepciones como pagadas."))
        for rec in self:
            if rec.state != "confirmado":
                raise UserError(
                    self.env._("El lote %s debe estar confirmado antes de pagarse.", rec.name)
                )
            rec.write({
                "state": "pagado",
                "fecha_pago": rec.fecha_pago or fields.Date.context_today(rec),
            })

    def action_cancelar(self):
        for rec in self:
            if rec.state == "pagado":
                raise UserError(
                    self.env._("El lote %s ya está pagado y no se puede cancelar.", rec.name)
                )
        self.aplicacion_ids.unlink()
        self.write({"state": "cancelado"})

    def action_volver_borrador(self):
        for rec in self:
            if rec.state not in ("confirmado", "cancelado"):
                raise UserError(
                    self.env._("Solo un lote confirmado o cancelado puede volver a borrador.")
                )
        self.write({"state": "borrador"})
