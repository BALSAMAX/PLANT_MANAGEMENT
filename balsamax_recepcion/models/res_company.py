from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    balsa_ancho_bulto = fields.Float(
        string="Ancho del bulto por defecto (pulg.)", default=45.0,
        help="Ancho que se propone en cada etiqueta nueva. Se puede cambiar bulto por bulto.",
    )
    balsa_ancho_pago_segunda = fields.Float(
        string="Ancho para pago de segunda (pulg.)", default=43.0,
        help="La madera de segunda se paga calculando con este ancho en lugar del ancho real.",
    )
    balsa_descuento_segunda = fields.Float(
        string="Descuento adicional de segunda (%)", default=25.0,
        help="Porcentaje que se descuenta del volumen de segunda después de aplicar el ancho de pago.",
    )
    balsa_producto_id = fields.Many2one(
        "product.product", string="Producto para facturas de madera verde",
        help="Producto que se usa en la factura de proveedor creada desde la recepción.",
    )
