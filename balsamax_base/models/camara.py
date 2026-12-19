from odoo import api, fields, models
from odoo.exceptions import ValidationError


class BalsamaxCamara(models.Model):
    _name = "balsamax.camara"
    _description = "Cámara de secado"
    _order = "sequence, code, id"

    name = fields.Char(string="Nombre", required=True)
    code = fields.Char(string="Código", required=True)
    sequence = fields.Integer(default=10)
    capacidad_bft = fields.Float(string="Capacidad (BFT)", digits=(16, 2))
    tipo = fields.Selection(
        [("secado", "Secado"), ("bodega", "Bodega de bloques"), ("otro", "Otro")],
        string="Uso",
        default="secado",
        required=True,
    )
    active = fields.Boolean(default=True)
    note = fields.Text(string="Observaciones")
    company_id = fields.Many2one(
        "res.company", string="Empresa", default=lambda self: self.env.company
    )

    @api.constrains("code", "company_id")
    def _check_code_unique(self):
        for rec in self:
            dup = self.search_count(
                [
                    ("id", "!=", rec.id),
                    ("code", "=", rec.code),
                    ("company_id", "=", rec.company_id.id),
                ]
            )
            if dup:
                raise ValidationError(
                    self.env._("Ya existe una cámara con el código %s.", rec.code)
                )

    @api.constrains("capacidad_bft")
    def _check_capacidad(self):
        for rec in self:
            if rec.capacidad_bft < 0:
                raise ValidationError(self.env._("La capacidad no puede ser negativa."))
