from odoo import api, fields, models
from odoo.exceptions import ValidationError


class BalsamaxLargo(models.Model):
    _name = "balsamax.largo"
    _description = "Largo de bulto (pies)"
    _order = "sequence, pies desc"

    name = fields.Char(string="Nombre", compute="_compute_name", store=True)
    pies = fields.Float(string="Largo (pies)", required=True, digits=(4, 2))
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    @api.depends("pies")
    def _compute_name(self):
        for rec in self:
            rec.name = ("%g pies" % rec.pies) if rec.pies else ""

    @api.constrains("pies")
    def _check_pies(self):
        for rec in self:
            if rec.pies <= 0:
                raise ValidationError(self.env._("El largo debe ser mayor que cero."))
            if self.search_count([("id", "!=", rec.id), ("pies", "=", rec.pies)]):
                raise ValidationError(self.env._("Ya existe el largo de %g pies.", rec.pies))
