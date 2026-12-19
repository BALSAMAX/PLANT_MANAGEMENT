from odoo import api, fields, models
from odoo.exceptions import UserError


class BalsamaxBulto(models.Model):
    _inherit = "balsamax.bulto"

    carga_id = fields.Many2one(
        "balsamax.carga", string="Carga (cámara-lote)", index=True, copy=False,
        ondelete="set null",
    )
    camara_id = fields.Many2one(related="carga_id.camara_id", store=True, string="Cámara")
    lote = fields.Integer(related="carga_id.lote", store=True, string="Lote")
    fecha_entrada_camara = fields.Date(
        related="carga_id.fecha_entrada", store=True, string="Entrada a cámara",
    )
    fecha_salida_camara = fields.Date(
        related="carga_id.fecha_salida", store=True, string="Salida de cámara",
    )
    ubicacion = fields.Selection(
        [
            ("patio", "Patio (esperando cámara)"),
            ("camara", "En cámara"),
            ("seco", "Seco, por entregar"),
            ("taller", "Entregado al taller"),
        ],
        string="Ubicación", compute="_compute_ubicacion", store=True,
    )

    @api.depends("carga_id", "carga_id.state", "calidad")
    def _compute_ubicacion(self):
        mapa = {"cargando": "camara", "secando": "camara", "seca": "seco", "entregada": "taller"}
        for rec in self:
            if rec.calidad == "rechazo":
                rec.ubicacion = False
            else:
                rec.ubicacion = mapa.get(rec.carga_id.state, "patio") if rec.carga_id else "patio"

    def write(self, vals):
        if "carga_id" in vals and not self.env.context.get("balsamax_mover_bulto"):
            bloqueados = self.filtered(
                lambda b: b.carga_id and b.carga_id.state not in ("cargando", "cancelada")
            )
            if bloqueados:
                raise UserError(self.env._(
                    "No se puede mover un bulto de una carga que ya está secando o descargada."
                ))
        return super().write(vals)
