from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

TIPOS_CARRO = [
    ("2filas", "2 filas"),
    ("3filas", "3 filas"),
    ("fc", "FC"),
    ("gh", "GH"),
    ("gd", "GD"),
    ("mula", "Mula"),
    ("furgon", "Furgón"),
    ("otro", "Otro"),
]


class BalsamaxRecepcion(models.Model):
    _name = "balsamax.recepcion"
    _description = "Recepción de madera verde (viaje)"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "fecha_llegada desc, id desc"

    name = fields.Char(
        string="N° recepción", required=True, readonly=True, copy=False, default="/",
        tracking=True,
    )
    company_id = fields.Many2one(
        "res.company", string="Empresa", required=True, default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(related="company_id.currency_id", string="Moneda")
    state = fields.Selection(
        [
            ("calificacion", "Calificación"),
            ("pendiente_factura", "Pendiente factura"),
            ("pendiente_pago", "Pendiente pago"),
            ("pagado", "Pagado"),
            ("cancelado", "Cancelado"),
        ],
        string="Estatus", default="calificacion", required=True, tracking=True, copy=False,
    )

    # --- Proveedor y viaje -------------------------------------------------
    partner_id = fields.Many2one(
        "res.partner", string="Proveedor", required=True, tracking=True,
        domain="[('balsa_proveedor', '=', True)]",
    )
    precio_bft = fields.Float(
        string="Precio (USD/BFT)", digits=(16, 4), tracking=True,
        compute="_compute_precio_bft", store=True, readonly=False, precompute=True,
    )
    fecha_llegada = fields.Date(
        string="Fecha de llegada", required=True, default=fields.Date.context_today, tracking=True,
    )
    hora_llegada = fields.Float(string="Hora de llegada")
    fecha_calificacion = fields.Date(
        string="Fecha de calificación", default=fields.Date.context_today, tracking=True,
    )
    viaje_semanal = fields.Integer(
        string="N° viaje semanal", copy=False,
        help="Número del viaje dentro de la semana. Se propone solo al guardar.",
    )
    viaje_proveedor = fields.Integer(
        string="N° viaje del proveedor", copy=False,
        help="Número de viaje de este proveedor en el año. Se propone solo al guardar.",
    )
    guia_spf = fields.Char(string="N° guía de movilización (SPF)", tracking=True, copy=False)
    volumen_guia_m3 = fields.Float(
        string="Volumen guía (m³)", digits=(16, 3),
        help="Volumen movilizado que figura en la guía del SPF.",
    )
    procedencia = fields.Char(string="Procedencia", help="Provincia / cantón de origen.")
    placa = fields.Char(string="Placa")
    chofer = fields.Char(string="Chofer")
    tipo_carro = fields.Selection(TIPOS_CARRO, string="Tipo de carro")
    camion_alto = fields.Float(string="Alto (m)", digits=(6, 2))
    camion_largo = fields.Float(string="Largo (m)", digits=(6, 2))
    camion_ancho = fields.Float(string="Ancho (m)", digits=(6, 2))
    camion_m3 = fields.Float(
        string="Volumen carga (m³)", compute="_compute_camion_m3", store=True, digits=(8, 2),
    )
    defectos = fields.Text(string="Defectos predominantes")
    calificado_por = fields.Many2one(
        "res.users", string="Elaborado por", default=lambda self: self.env.user,
    )
    aprobado_por = fields.Many2one("res.users", string="Aprobado por", copy=False, readonly=True)

    # --- Bultos y totales ----------------------------------------------------
    bulto_ids = fields.One2many("balsamax.bulto", "recepcion_id", string="Bultos")
    bulto_count = fields.Integer(string="N° bultos", compute="_compute_totales", store=True)
    bft_primera = fields.Float(string="BFT primera", compute="_compute_totales", store=True, digits=(16, 2))
    bft_segunda = fields.Float(
        string="BFT segunda (físico)", compute="_compute_totales", store=True, digits=(16, 2),
    )
    bft_segunda_pagado = fields.Float(
        string="BFT segunda a pagar", compute="_compute_totales", store=True, digits=(16, 2),
    )
    descuento_segunda = fields.Float(
        string="Descuento segunda (BFT)", compute="_compute_totales", store=True, digits=(16, 2),
    )
    bft_rechazo = fields.Float(string="BFT rechazo (PNC)", compute="_compute_totales", store=True, digits=(16, 2))
    bft_ingreso = fields.Float(
        string="BFT total ingreso", compute="_compute_totales", store=True, digits=(16, 2),
        help="Todo lo que llegó en el camión: primera + segunda + rechazo (volumen físico).",
    )
    bft_aceptado = fields.Float(
        string="BFT aceptado real", compute="_compute_totales", store=True, digits=(16, 2),
        help="Primera + segunda, volumen real. Base del rendimiento real de la madera.",
    )
    bft_pagar = fields.Float(
        string="BFT aceptado pagado", compute="_compute_totales", store=True, digits=(16, 2),
        tracking=True,
        help="Primera + segunda con descuentos de pago. Base del rendimiento y desperdicio oficiales.",
    )
    pct_descuento = fields.Float(
        string="% descuento efectivo", compute="_compute_totales", store=True, digits=(5, 2),
        aggregator="avg",
        help="(BFT real − BFT pagado) ÷ BFT real. Sirve para evaluar si la forma de descontar es justa.",
    )
    pct_fino = fields.Float(
        string="% fino (1\" a 2\")", compute="_compute_totales", store=True, digits=(5, 2),
        aggregator="avg",
    )

    # --- Valores y pago ------------------------------------------------------
    monto_total = fields.Monetary(
        string="Valor total", compute="_compute_valores", store=True, tracking=True,
    )
    anticipo_monto = fields.Monetary(string="Anticipo", tracking=True)
    anticipo_fecha = fields.Date(string="Fecha del anticipo")
    anticipo_comprobante = fields.Char(string="Comprobante del anticipo")
    saldo_pagar = fields.Monetary(
        string="Valor a cancelar", compute="_compute_valores", store=True, tracking=True,
    )
    factura_id = fields.Many2one(
        "account.move", string="Factura del proveedor", copy=False, tracking=True,
        domain="[('move_type', '=', 'in_invoice'), ('partner_id', '=', partner_id)]",
    )
    factura_estado_pago = fields.Selection(
        related="factura_id.payment_state", string="Estado de pago de la factura",
    )
    fecha_pago = fields.Date(string="Fecha de pago", copy=False, tracking=True)
    pago_comprobante = fields.Char(string="Comprobante de pago", copy=False, tracking=True)
    note = fields.Text(string="Observaciones")

    # ------------------------------------------------------------------
    # Cálculos
    # ------------------------------------------------------------------
    @api.depends("partner_id")
    def _compute_precio_bft(self):
        for rec in self:
            if rec.partner_id and not rec.precio_bft:
                rec.precio_bft = rec.partner_id.balsa_precio_bft

    @api.depends("camion_alto", "camion_largo", "camion_ancho")
    def _compute_camion_m3(self):
        for rec in self:
            rec.camion_m3 = rec.camion_alto * rec.camion_largo * rec.camion_ancho

    @api.depends("bulto_ids.bft", "bulto_ids.bft_pagado", "bulto_ids.calidad", "bulto_ids.grosor")
    def _compute_totales(self):
        for rec in self:
            primera = rec.bulto_ids.filtered(lambda b: b.calidad == "primera")
            segunda = rec.bulto_ids.filtered(lambda b: b.calidad == "segunda")
            rechazo = rec.bulto_ids.filtered(lambda b: b.calidad == "rechazo")
            aceptados = primera | segunda
            rec.bulto_count = len(aceptados)
            rec.bft_primera = sum(primera.mapped("bft"))
            rec.bft_segunda = sum(segunda.mapped("bft"))
            rec.bft_segunda_pagado = sum(segunda.mapped("bft_pagado"))
            rec.descuento_segunda = rec.bft_segunda - rec.bft_segunda_pagado
            rec.bft_rechazo = sum(rechazo.mapped("bft"))
            rec.bft_aceptado = rec.bft_primera + rec.bft_segunda
            rec.bft_ingreso = rec.bft_aceptado + rec.bft_rechazo
            rec.bft_pagar = sum(aceptados.mapped("bft_pagado"))
            rec.pct_descuento = (
                (rec.bft_aceptado - rec.bft_pagar) / rec.bft_aceptado * 100.0
            ) if rec.bft_aceptado else 0.0
            fino = sum(aceptados.filtered(lambda b: b.grosor == "fina").mapped("bft"))
            rec.pct_fino = (fino / rec.bft_aceptado * 100.0) if rec.bft_aceptado else 0.0

    @api.depends("bft_pagar", "precio_bft", "anticipo_monto")
    def _compute_valores(self):
        for rec in self:
            rec.monto_total = rec.currency_id.round(rec.bft_pagar * rec.precio_bft) if rec.currency_id \
                else rec.bft_pagar * rec.precio_bft
            rec.saldo_pagar = rec.monto_total - rec.anticipo_monto

    # ------------------------------------------------------------------
    # Validaciones
    # ------------------------------------------------------------------
    @api.constrains("precio_bft", "anticipo_monto", "volumen_guia_m3")
    def _check_no_negativos(self):
        for rec in self:
            if min(rec.precio_bft, rec.anticipo_monto, rec.volumen_guia_m3) < 0:
                raise ValidationError(self.env._("Precio, anticipo y volumen no pueden ser negativos."))

    @api.constrains("guia_spf", "company_id", "state")
    def _check_guia_unica(self):
        for rec in self.filtered(lambda r: r.guia_spf and r.state != "cancelado"):
            dup = self.search([
                ("id", "!=", rec.id), ("guia_spf", "=", rec.guia_spf),
                ("company_id", "=", rec.company_id.id), ("state", "!=", "cancelado"),
            ], limit=1)
            if dup:
                raise ValidationError(self.env._(
                    "La guía SPF %(g)s ya está registrada en la recepción %(r)s.",
                    g=rec.guia_spf, r=dup.name,
                ))

    @api.constrains("fecha_llegada", "fecha_calificacion")
    def _check_fechas(self):
        for rec in self:
            if rec.fecha_calificacion and rec.fecha_calificacion < rec.fecha_llegada:
                raise ValidationError(
                    self.env._("La fecha de calificación no puede ser anterior a la llegada.")
                )

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        Seq = self.env["ir.sequence"]
        for vals in vals_list:
            fecha = fields.Date.to_date(vals.get("fecha_llegada")) or fields.Date.context_today(self)
            if vals.get("name", "/") == "/":
                vals["name"] = Seq.with_context(ir_sequence_date=fecha).next_by_code(
                    "balsamax.recepcion") or "/"
        records = super().create(vals_list)
        records._proponer_numeros_viaje()
        return records

    def _proponer_numeros_viaje(self):
        for rec in self:
            fecha = rec.fecha_llegada
            if not rec.viaje_proveedor and rec.partner_id:
                rec.viaje_proveedor = self.search_count([
                    ("partner_id", "=", rec.partner_id.id),
                    ("state", "!=", "cancelado"),
                    ("fecha_llegada", ">=", fecha.replace(month=1, day=1)),
                    ("fecha_llegada", "<=", fecha),
                    ("id", "!=", rec.id),
                ]) + 1
            if not rec.viaje_semanal:
                lunes = fields.Date.subtract(fecha, days=fecha.weekday())
                rec.viaje_semanal = self.search_count([
                    ("state", "!=", "cancelado"),
                    ("fecha_llegada", ">=", lunes),
                    ("fecha_llegada", "<=", fecha),
                    ("id", "!=", rec.id),
                ]) + 1

    def unlink(self):
        if any(rec.state not in ("calificacion", "cancelado") for rec in self):
            raise UserError(self.env._(
                "Solo se pueden eliminar recepciones en calificación o canceladas."
            ))
        return super().unlink()

    # ------------------------------------------------------------------
    # Acciones
    # ------------------------------------------------------------------
    def action_cerrar_calificacion(self):
        for rec in self.filtered(lambda r: r.state == "calificacion"):
            faltan = []
            if not rec.guia_spf:
                faltan.append(self.env._("guía SPF"))
            if not rec.bulto_ids.filtered(lambda b: b.calidad != "rechazo"):
                faltan.append(self.env._("bultos de primera o segunda"))
            if not rec.precio_bft:
                faltan.append(self.env._("precio por BFT"))
            if faltan:
                raise UserError(self.env._(
                    "No se puede cerrar la calificación de %(r)s. Falta: %(f)s.",
                    r=rec.name, f=", ".join(faltan),
                ))
            rec.bulto_ids._asignar_codigo()
            rec.write({
                "state": "pendiente_factura",
                "fecha_calificacion": rec.fecha_calificacion or fields.Date.context_today(rec),
            })

    def action_crear_factura(self):
        self.ensure_one()
        if self.state != "pendiente_factura":
            raise UserError(self.env._("La recepción debe estar en 'Pendiente factura'."))
        if self.factura_id:
            raise UserError(self.env._("Esta recepción ya tiene una factura vinculada."))
        producto = self.company_id.balsa_producto_id or self.env.ref(
            "balsamax_recepcion.producto_madera_verde", raise_if_not_found=False)
        if not producto:
            raise UserError(self.env._(
                "Configure el producto para facturas de madera verde en BALSAMAX ▸ Configuración."
            ))
        factura = self.env["account.move"].create({
            "move_type": "in_invoice",
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
            "invoice_date": fields.Date.context_today(self),
            "invoice_origin": self.name,
            "invoice_line_ids": [(0, 0, {
                "product_id": producto.id,
                "name": self.env._(
                    "Madera de balsa verde – %(r)s – guía %(g)s",
                    r=self.name, g=self.guia_spf or "",
                ),
                "quantity": self.bft_pagar,
                "price_unit": self.precio_bft,
            })],
        })
        self.write({"factura_id": factura.id, "state": "pendiente_pago"})
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "res_id": factura.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_factura_registrada(self):
        """Para cuando la factura se registró directamente en Contabilidad."""
        for rec in self:
            if rec.state != "pendiente_factura" or not rec.factura_id:
                raise UserError(self.env._(
                    "Seleccione la factura del proveedor antes de continuar (%s).", rec.name
                ))
            rec.state = "pendiente_pago"

    def action_ver_factura(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "res_id": self.factura_id.id,
            "view_mode": "form",
        }

    def action_marcar_pagado(self):
        if not self.env.user.has_group("balsamax_base.group_balsamax_manager"):
            raise UserError(self.env._("Solo el jefe de planta puede marcar recepciones como pagadas."))
        for rec in self:
            if rec.state != "pendiente_pago":
                raise UserError(self.env._("La recepción %s no está pendiente de pago.", rec.name))
            rec.write({
                "state": "pagado",
                "fecha_pago": rec.fecha_pago or fields.Date.context_today(rec),
                "aprobado_por": self.env.user.id,
            })

    def action_cancelar(self):
        for rec in self:
            if rec.state == "pagado":
                raise UserError(self.env._("La recepción %s ya está pagada.", rec.name))
            if rec.factura_id and rec.factura_id.state == "posted":
                raise UserError(self.env._(
                    "Anule primero la factura %s en Contabilidad.", rec.factura_id.name
                ))
        self.write({"state": "cancelado"})

    def action_volver_calificacion(self):
        for rec in self:
            if rec.state not in ("pendiente_factura", "cancelado") or rec.factura_id:
                raise UserError(self.env._(
                    "Solo vuelve a calificación una recepción sin factura (pendiente de factura o cancelada)."
                ))
        self.write({"state": "calificacion"})
