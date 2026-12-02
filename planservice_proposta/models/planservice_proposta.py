# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class PlanserviceProposta(models.Model):
    _name = "planservice.proposta"
    _description = "Proposta de Serviços Planservice"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    name = fields.Char(
        string="Número",
        required=True,
        copy=False,
        help="Código da proposta, ex.: 26CT068C.",
    )
    revision = fields.Char(string="Revisão", default="R0", required=True)
    date = fields.Date(string="Data", default=fields.Date.context_today, required=True)
    state = fields.Selection(
        selection=[
            ("draft", "Rascunho"),
            ("sent", "Enviada"),
            ("approved", "Aprovada"),
            ("refused", "Recusada"),
        ],
        string="Situação",
        default="draft",
        required=True,
        tracking=True,
    )
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Cliente",
        required=True,
        tracking=True,
    )
    client_contact = fields.Char(string="Contato no cliente")
    client_unit = fields.Char(string="Unidade / obra")
    contract_reference = fields.Char(string="Referência do contrato")
    sap_order_code = fields.Char(string="Código SAP do pedido")
    signer = fields.Char(string="Assinatura (nome e cargo)")
    objective = fields.Text(string="Objetivo e escopo do cliente")
    line_ids = fields.One2many(
        comodel_name="planservice.proposta.line",
        inverse_name="proposta_id",
        string="Itens",
    )
    currency_id = fields.Many2one(
        comodel_name="res.currency",
        default=lambda self: self.env.company.currency_id,
        required=True,
    )
    amount_total = fields.Monetary(
        string="Valor total dos honorários",
        compute="_compute_amount_total",
        store=True,
        currency_field="currency_id",
    )
    reimbursable_estimate = fields.Monetary(
        string="Estimativa de despesas reembolsáveis",
        currency_field="currency_id",
        help="Despesas diretas (viagem, hospedagem, refeições), reembolsadas à parte.",
    )

    _sql_constraints = [
        (
            "name_revision_uniq",
            "unique(name, revision)",
            "Já existe uma proposta com este número e revisão.",
        ),
    ]

    @api.depends("line_ids.amount")
    def _compute_amount_total(self):
        for proposta in self:
            proposta.amount_total = sum(proposta.line_ids.mapped("amount"))
