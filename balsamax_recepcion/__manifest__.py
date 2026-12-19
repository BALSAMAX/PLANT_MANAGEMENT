{
    "name": "BALSAMAX - Recepción de madera verde",
    "summary": "Recepción por viaje con bultos etiquetados (código de 6 dígitos), "
               "calificación primera/segunda/rechazo, anticipo y factura de proveedor",
    "version": "20.0.2.0.0",
    "category": "Manufacturing",
    "author": "BALSAMAX S.A.S.",
    "website": "https://github.com/BALSAMAX/plant_management",
    "license": "LGPL-3",
    "depends": ["balsamax_base", "account"],
    "data": [
        "security/ir.model.access.csv",
        "security/recepcion_rules.xml",
        "data/ir_sequence_data.xml",
        "data/product_data.xml",
        "report/recepcion_report.xml",
        "views/recepcion_views.xml",
        "views/bulto_views.xml",
        "views/res_partner_views.xml",
        "views/res_company_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
}
