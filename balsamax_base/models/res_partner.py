from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    balsa_proveedor = fields.Boolean(
        string="Proveedor de balsa",
        help="Marca a los proveedores que entregan madera verde a la planta.",
    )
    balsa_codigo_mag = fields.Char(
        string="Código productor MAG/SPF",
        help="Código del productor o del predio en el Sistema de Producción Forestal.",
    )
    balsa_zona = fields.Char(string="Zona de origen")
