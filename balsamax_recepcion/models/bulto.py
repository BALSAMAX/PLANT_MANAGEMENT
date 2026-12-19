from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

ESPESORES = [
    ("10", '1"'),
    ("15", '1½"'),
    ("20", '2"'),
    ("25", '2½"'),
    ("30", '3"'),
    ("35", '3½"'),
    ("40", '4"'),
]
FINOS = ("10", "15", "20")


class BalsamaxBulto(models.Model):
    _name = "balsamax.bulto"
    _description = "Bulto de madera (etiqueta)"
    _order = "recepcion_id desc, sequence, id"

    name = fields.Char(
        string="Código", required=True, readonly=True, copy=False, default="/", index=True,
        help="6 dígitos: los 2 primeros indican el espesor (10 = 1\", 15 = 1½\", 20 = 2\"...) "
             "y los 4 siguientes la secuencia de ese espesor en el año.",
    )
    sequence = fields.Integer(default=10)
    recepcion_id = fields.Many2one(
        "balsamax.recepcion", string="Recepción", required=True, ondelete="cascade", index=True,
    )
    partner_id = fields.Many2one(
        related="recepcion_id.partner_id", store=True, string="Proveedor",
    )
    fecha_llegada = fields.Date(
        related="recepcion_id.fecha_llegada", store=True, string="Fecha de llegada",
    )
    anio = fields.Integer(string="Año", readonly=True, copy=False, index=True)
    company_id = fields.Many2one(related="recepcion_id.company_id", store=True)

    calidad = fields.Selection(
        [("primera", "Primera"), ("segunda", "Segunda"), ("rechazo", "Rechazo (PNC)")],
        string="Calidad", required=True, default="primera",
    )
    espesor_code = fields.Selection(ESPESORES, string="Espesor", required=True)
    espesor = fields.Float(
        string="Espesor (pulg.)", compute="_compute_espesor", store=True, digits=(4, 2),
    )
    grosor = fields.Selection(
        [("fina", "Fina (1\" a 2\")"), ("gruesa", "Gruesa (2½\" a 4\")")],
        string="Fina / gruesa", compute="_compute_espesor", store=True,
    )
    largo = fields.Float(string="Largo (pies)", required=True, default=4.0, digits=(4, 2))
    ancho = fields.Float(
        string="Ancho (pulg.)", required=True, digits=(5, 2),
        default=lambda self: self.env.company.balsa_ancho_bulto or 45.0,
        help="Ancho del bulto anotado en la etiqueta.",
    )
    plantillas = fields.Float(string="Plantillas", required=True, digits=(8, 2))

    bft = fields.Float(
        string="BFT real", compute="_compute_bft", store=True, digits=(16, 3),
        help="Volumen real del bulto según su etiqueta: plantillas × espesor × largo × ancho / 12. "
             "Sirve para ver el rendimiento real de la madera.",
    )
    bft_pagado = fields.Float(
        string="BFT pagado", compute="_compute_bft", store=True, digits=(16, 3),
        help="Volumen que se paga. Primera: igual al real. Segunda: ancho de pago y descuento. "
             "Rechazo: cero. Es la base del rendimiento y desperdicio oficiales.",
    )
    descuento_bft = fields.Float(
        string="Descuento (BFT)", compute="_compute_bft", store=True, digits=(16, 3),
        help="Diferencia entre el BFT real y el pagado.",
    )
    observacion = fields.Char(string="Observación")

    @api.depends("espesor_code")
    def _compute_espesor(self):
        for rec in self:
            rec.espesor = int(rec.espesor_code) / 10.0 if rec.espesor_code else 0.0
            rec.grosor = (
                False if not rec.espesor_code
                else "fina" if rec.espesor_code in FINOS else "gruesa"
            )

    @api.depends(
        "plantillas", "espesor", "largo", "ancho", "calidad",
        "company_id.balsa_ancho_pago_segunda",
        "company_id.balsa_descuento_segunda",
    )
    def _compute_bft(self):
        for rec in self:
            company = rec.company_id or self.env.company
            base = rec.plantillas * rec.espesor * rec.largo
            rec.bft = base * rec.ancho / 12.0
            if rec.calidad == "primera":
                rec.bft_pagado = rec.bft
            elif rec.calidad == "segunda":
                rec.bft_pagado = (
                    base * company.balsa_ancho_pago_segunda / 12.0
                    * (1 - company.balsa_descuento_segunda / 100.0)
                )
            else:
                rec.bft_pagado = 0.0
            rec.descuento_bft = rec.bft - rec.bft_pagado if rec.calidad != "rechazo" else 0.0

    @api.constrains("plantillas", "largo", "ancho")
    def _check_medidas(self):
        for rec in self:
            if rec.plantillas <= 0 or rec.largo <= 0 or rec.ancho <= 0:
                raise ValidationError(
                    self.env._("Plantillas, largo y ancho deben ser mayores que cero (bulto %s).", rec.name)
                )

    @api.constrains("name", "anio", "company_id")
    def _check_codigo_unico(self):
        for rec in self.filtered(lambda r: r.name and r.name != "/" and r.calidad != "rechazo"):
            if self.search_count([
                ("id", "!=", rec.id), ("name", "=", rec.name),
                ("anio", "=", rec.anio), ("company_id", "=", rec.company_id.id),
            ]):
                raise ValidationError(
                    self.env._("El código %(c)s ya existe en %(a)s.", c=rec.name, a=rec.anio)
                )

    def _asignar_codigo(self):
        """Primera y segunda reciben código EESSSS; el rechazo no lleva etiqueta."""
        Seq = self.env["ir.sequence"]
        for rec in self:
            if rec.name not in (False, "/"):
                continue
            fecha = rec.recepcion_id.fecha_llegada or fields.Date.context_today(rec)
            rec.anio = fecha.year
            if rec.calidad == "rechazo":
                rec.name = "PNC"
                continue
            codigo = Seq.with_context(ir_sequence_date=fecha).next_by_code(
                "balsamax.bulto.%s" % rec.espesor_code
            )
            if not codigo:
                raise UserError(
                    self.env._("No existe la secuencia para el espesor %s.", rec.espesor_code)
                )
            rec.name = codigo

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.filtered(lambda r: r.recepcion_id.state != "calificacion")._asignar_codigo()
        return records

    def write(self, vals):
        if "espesor_code" in vals or "calidad" in vals:
            if self.filtered(lambda r: r.name not in (False, "/", "PNC")):
                raise UserError(self.env._(
                    "No se puede cambiar el espesor ni la calidad de un bulto que ya tiene "
                    "código. Elimine la línea y regístrela de nuevo."
                ))
        return super().write(vals)
