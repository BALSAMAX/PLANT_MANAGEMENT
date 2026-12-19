from odoo import api, fields, models
from odoo.exceptions import ValidationError


class BalsamaxCategoriaMadera(models.Model):
    _name = "balsamax.categoria.madera"
    _description = "Categoría de madera"
    _order = "etapa, sequence, id"

    name = fields.Char(string="Nombre", required=True, translate=True)
    code = fields.Char(string="Código", required=True)
    sequence = fields.Integer(default=10)
    etapa = fields.Selection(
        [
            ("verde", "Madera verde"),
            ("taller", "Taller"),
            ("bloque", "Bloque"),
        ],
        string="Etapa",
        required=True,
    )
    es_aprovechable = fields.Boolean(
        string="Cuenta como aprovechada",
        default=True,
        help="Desmarcar para rechazos y madera no conforme: no suma al rendimiento.",
    )
    active = fields.Boolean(default=True)

    @api.constrains("code")
    def _check_code_unique(self):
        for rec in self:
            if self.search_count([("id", "!=", rec.id), ("code", "=", rec.code)]):
                raise ValidationError(
                    self.env._("Ya existe una categoría con el código %s.", rec.code)
                )
