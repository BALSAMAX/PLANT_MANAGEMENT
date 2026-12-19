import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

ESPESOR_CAMPOS = {
    "10": "bft_10", "15": "bft_15", "20": "bft_20", "25": "bft_25",
    "30": "bft_30", "35": "bft_35", "40": "bft_40",
}


class BalsamaxCarga(models.Model):
    _name = "balsamax.carga"
    _description = "Carga de cámara (cámara-lote)"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "fecha_entrada desc, id desc"

    name = fields.Char(string="Carga", compute="_compute_name", store=True, index=True)
    camara_id = fields.Many2one(
        "balsamax.camara", string="Cámara", required=True, tracking=True,
        domain="[('tipo', '=', 'secado')]",
    )
    lote = fields.Integer(
        string="Lote", tracking=True, copy=False,
        help="Número de carga de esta cámara. Se propone el siguiente al guardar.",
    )
    anio = fields.Integer(string="Año", compute="_compute_anio", store=True)
    company_id = fields.Many2one(
        "res.company", string="Empresa", required=True, default=lambda self: self.env.company,
    )
    state = fields.Selection(
        [
            ("cargando", "Cargando"),
            ("secando", "Secando"),
            ("seca", "Seca (descargada)"),
            ("entregada", "Entregada al taller"),
            ("cancelada", "Cancelada"),
        ],
        string="Estado", default="cargando", required=True, tracking=True, copy=False,
    )
    fecha_entrada = fields.Date(
        string="Entrada a cámara", required=True, default=fields.Date.context_today, tracking=True,
    )
    dias_estimados = fields.Integer(string="Días de secado previstos", default=12)
    fecha_salida_estimada = fields.Date(
        string="Salida estimada", compute="_compute_fechas", store=True,
    )
    fecha_salida = fields.Date(string="Salida de cámara", tracking=True, copy=False)
    dias_en_camara = fields.Integer(string="Días en cámara", compute="_compute_dias")
    dias_para_terminar = fields.Integer(string="Días para terminar", compute="_compute_dias")
    humedad_final = fields.Float(string="Humedad final (%)", digits=(5, 1), tracking=True)
    responsable_id = fields.Many2one(
        "res.users", string="Responsable", default=lambda self: self.env.user,
    )
    note = fields.Text(string="Observaciones")

    bulto_ids = fields.One2many("balsamax.bulto", "carga_id", string="Bultos")
    codigos_por_agregar = fields.Text(
        string="Códigos a agregar",
        help="Escriba o escanee los códigos de 6 dígitos separados por espacio, coma o salto de línea.",
    )

    etiquetas = fields.Integer(string="N° etiquetas", compute="_compute_totales", store=True)
    bft_10 = fields.Float(string='1"', compute="_compute_totales", store=True, digits=(16, 2))
    bft_15 = fields.Float(string='1½"', compute="_compute_totales", store=True, digits=(16, 2))
    bft_20 = fields.Float(string='2"', compute="_compute_totales", store=True, digits=(16, 2))
    bft_25 = fields.Float(string='2½"', compute="_compute_totales", store=True, digits=(16, 2))
    bft_30 = fields.Float(string='3"', compute="_compute_totales", store=True, digits=(16, 2))
    bft_35 = fields.Float(string='3½"', compute="_compute_totales", store=True, digits=(16, 2))
    bft_40 = fields.Float(string='4"', compute="_compute_totales", store=True, digits=(16, 2))
    bft_fina = fields.Float(string='Fina (1" a 2")', compute="_compute_totales", store=True, digits=(16, 2))
    bft_gruesa = fields.Float(string='Gruesa (2½" a 4")', compute="_compute_totales", store=True, digits=(16, 2))
    bft_primera = fields.Float(string="BFT primera", compute="_compute_totales", store=True, digits=(16, 2))
    bft_segunda = fields.Float(string="BFT segunda", compute="_compute_totales", store=True, digits=(16, 2))
    bft_real = fields.Float(string="BFT real", compute="_compute_totales", store=True, digits=(16, 2))
    bft_pagado = fields.Float(string="BFT pagado", compute="_compute_totales", store=True, digits=(16, 2))
    ocupacion = fields.Float(
        string="% ocupación", compute="_compute_totales", store=True, digits=(5, 1),
        aggregator="avg", help="BFT real ÷ capacidad de la cámara.",
    )

    entrega_ids = fields.Many2many(
        "balsamax.entrega.taller", "balsamax_entrega_carga_rel", "carga_id", "entrega_id",
        string="Actas de entrega", copy=False,
    )
    entrega_id = fields.Many2one(
        "balsamax.entrega.taller", string="Acta de entrega", compute="_compute_entrega", store=True,
    )
    fecha_entrega = fields.Date(related="entrega_id.fecha", store=True, string="Fecha de entrega")

    # ------------------------------------------------------------------
    @api.depends("camara_id.code", "lote")
    def _compute_name(self):
        for rec in self:
            rec.name = "%s-%s" % (rec.camara_id.code or "?", rec.lote or "?")

    @api.depends("fecha_entrada")
    def _compute_anio(self):
        for rec in self:
            rec.anio = rec.fecha_entrada.year if rec.fecha_entrada else 0

    @api.depends("fecha_entrada", "dias_estimados")
    def _compute_fechas(self):
        for rec in self:
            rec.fecha_salida_estimada = (
                rec.fecha_entrada + timedelta(days=rec.dias_estimados or 0)
                if rec.fecha_entrada else False
            )

    def _compute_dias(self):
        hoy = fields.Date.context_today(self)
        for rec in self:
            fin = rec.fecha_salida or hoy
            rec.dias_en_camara = (fin - rec.fecha_entrada).days if rec.fecha_entrada else 0
            if rec.state in ("cargando", "secando") and rec.fecha_salida_estimada:
                rec.dias_para_terminar = max((rec.fecha_salida_estimada - hoy).days, 0)
            else:
                rec.dias_para_terminar = 0

    @api.depends(
        "bulto_ids.bft", "bulto_ids.bft_pagado", "bulto_ids.espesor_code",
        "bulto_ids.calidad", "bulto_ids.grosor", "camara_id.capacidad_bft",
    )
    def _compute_totales(self):
        for rec in self:
            bultos = rec.bulto_ids
            for code, campo in ESPESOR_CAMPOS.items():
                rec[campo] = sum(bultos.filtered(lambda b, c=code: b.espesor_code == c).mapped("bft"))
            rec.etiquetas = len(bultos)
            rec.bft_fina = sum(bultos.filtered(lambda b: b.grosor == "fina").mapped("bft"))
            rec.bft_gruesa = sum(bultos.filtered(lambda b: b.grosor == "gruesa").mapped("bft"))
            rec.bft_primera = sum(bultos.filtered(lambda b: b.calidad == "primera").mapped("bft"))
            rec.bft_segunda = sum(bultos.filtered(lambda b: b.calidad == "segunda").mapped("bft"))
            rec.bft_real = sum(bultos.mapped("bft"))
            rec.bft_pagado = sum(bultos.mapped("bft_pagado"))
            cap = rec.camara_id.capacidad_bft
            rec.ocupacion = rec.bft_real / cap * 100.0 if cap else 0.0

    @api.depends("entrega_ids.state")
    def _compute_entrega(self):
        for rec in self:
            confirmadas = rec.entrega_ids.filtered(lambda e: e.state == "confirmada")
            rec.entrega_id = confirmadas[:1]

    # ------------------------------------------------------------------
    @api.constrains("camara_id", "lote", "anio", "state")
    def _check_unica(self):
        for rec in self.filtered(lambda r: r.lote and r.state != "cancelada"):
            if self.search_count([
                ("id", "!=", rec.id), ("camara_id", "=", rec.camara_id.id),
                ("lote", "=", rec.lote), ("anio", "=", rec.anio), ("state", "!=", "cancelada"),
            ]):
                raise ValidationError(self.env._("Ya existe la carga %s en %s.", rec.name, rec.anio))

    @api.constrains("camara_id", "state")
    def _check_camara_ocupada(self):
        for rec in self.filtered(lambda r: r.state in ("cargando", "secando")):
            otra = self.search([
                ("id", "!=", rec.id), ("camara_id", "=", rec.camara_id.id),
                ("state", "in", ("cargando", "secando")),
            ], limit=1)
            if otra:
                raise ValidationError(self.env._(
                    "La cámara %(c)s ya tiene la carga %(o)s sin descargar.",
                    c=rec.camara_id.name, o=otra.name,
                ))

    @api.constrains("fecha_entrada", "fecha_salida")
    def _check_fechas(self):
        for rec in self:
            if rec.fecha_salida and rec.fecha_salida < rec.fecha_entrada:
                raise ValidationError(self.env._("La salida no puede ser anterior a la entrada."))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for rec in records.filtered(lambda r: not r.lote):
            ultimo = self.search(
                [("camara_id", "=", rec.camara_id.id), ("id", "!=", rec.id),
                 ("state", "!=", "cancelada")],
                order="lote desc", limit=1,
            )
            rec.lote = (ultimo.lote or 0) + 1
        return records

    def unlink(self):
        if any(rec.state not in ("cargando", "cancelada") for rec in self):
            raise UserError(self.env._("Solo se pueden eliminar cargas en estado 'Cargando' o canceladas."))
        self.bulto_ids.write({"carga_id": False})
        return super().unlink()

    # ------------------------------------------------------------------
    def action_agregar_codigos(self):
        Bulto = self.env["balsamax.bulto"]
        for rec in self:
            if rec.state != "cargando":
                raise UserError(self.env._("Solo se agregan bultos mientras la carga está 'Cargando'."))
            codigos = [c for c in re.split(r"[\s,;]+", rec.codigos_por_agregar or "") if c]
            if not codigos:
                continue
            anio = rec.fecha_entrada.year
            problemas, agregar = [], Bulto
            for codigo in dict.fromkeys(codigos):
                bulto = Bulto.search([
                    ("name", "=", codigo), ("calidad", "!=", "rechazo"),
                    ("company_id", "=", rec.company_id.id),
                    ("anio", "in", (anio, anio - 1)),
                ], order="anio desc", limit=1)
                if not bulto:
                    problemas.append(self.env._("%s: no existe", codigo))
                elif bulto.recepcion_id.state in ("calificacion", "cancelado"):
                    problemas.append(self.env._("%s: su recepción no está cerrada", codigo))
                elif bulto.carga_id and bulto.carga_id != rec:
                    problemas.append(self.env._("%(c)s: ya está en la carga %(k)s", c=codigo, k=bulto.carga_id.name))
                else:
                    agregar |= bulto
            if problemas:
                raise UserError(self.env._(
                    "No se agregó ningún bulto. Corrija estos códigos:\n%s", "\n".join(problemas)
                ))
            agregar.with_context(balsamax_mover_bulto=True).write({"carga_id": rec.id})
            rec.codigos_por_agregar = False
            rec.message_post(body=self.env._("Se agregaron %s bultos.", len(agregar)))

    def action_quitar_bultos(self):
        """Quita todos los bultos (solo en 'Cargando')."""
        for rec in self:
            if rec.state != "cargando":
                raise UserError(self.env._("Solo se quitan bultos mientras la carga está 'Cargando'."))
            rec.bulto_ids.with_context(balsamax_mover_bulto=True).write({"carga_id": False})

    def action_iniciar_secado(self):
        for rec in self:
            if rec.state != "cargando":
                continue
            if not rec.bulto_ids:
                raise UserError(self.env._("La carga %s no tiene bultos.", rec.name))
            rec.state = "secando"

    def action_descargar(self):
        for rec in self:
            if rec.state != "secando":
                raise UserError(self.env._("La carga %s no está secando.", rec.name))
            rec.write({
                "state": "seca",
                "fecha_salida": rec.fecha_salida or fields.Date.context_today(rec),
            })

    def action_volver_cargando(self):
        for rec in self:
            if rec.state not in ("secando", "cancelada"):
                raise UserError(self.env._("Solo vuelve a 'Cargando' una carga secando o cancelada."))
        self.write({"state": "cargando", "fecha_salida": False})

    def action_cancelar(self):
        for rec in self:
            if rec.state != "cargando":
                raise UserError(self.env._("Solo se cancela una carga en estado 'Cargando'."))
            rec.bulto_ids.with_context(balsamax_mover_bulto=True).write({"carga_id": False})
        self.write({"state": "cancelada"})
