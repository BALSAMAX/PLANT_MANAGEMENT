{
    "name": "BALSAMAX - Secado en cámaras",
    "summary": "Cargas cámara-lote con bultos por código, volumen por espesor (real y pagado), "
               "días de secado y actas de entrega al taller",
    "version": "20.0.1.0.0",
    "category": "Manufacturing",
    "author": "BALSAMAX S.A.S.",
    "website": "https://github.com/BALSAMAX/plant_management",
    "license": "LGPL-3",
    "depends": ["balsamax_recepcion"],
    "data": [
        "security/ir.model.access.csv",
        "security/secado_rules.xml",
        "data/ir_sequence_data.xml",
        "report/secado_reports.xml",
        "views/carga_views.xml",
        "views/entrega_views.xml",
        "views/camara_views.xml",
        "views/bulto_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
}
