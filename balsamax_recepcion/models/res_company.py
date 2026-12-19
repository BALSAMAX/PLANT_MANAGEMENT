from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    balsa_ancho_bulto = fields.Float(
        string="Ancho del bulto (pulg.)", default=45.0,
        help="Volumen físico del bulto = plantillas × espesor × largo × ancho / 12. "
             "Se usa para inventario y para pagar la madera de primera.",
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
