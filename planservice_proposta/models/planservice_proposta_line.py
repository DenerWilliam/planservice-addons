# Copyright 2026 Escodoo
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import fields, models


class PlanservicePropostaLine(models.Model):
    _name = "planservice.proposta.line"
    _description = "Item da Proposta Planservice"
    _order = "sequence, id"

    proposta_id = fields.Many2one(
        comodel_name="planservice.proposta",
        string="Proposta",
        required=True,
        ondelete="cascade",
    )
    sequence = fields.Integer(string="Sequência", default=10)
    item_code = fields.Char(string="Item", help="Ex.: ITEM 01 - CQP.")
    kind = fields.Selection(
        selection=[
            ("cqp", "CQP - Controle de qualidade de projeto"),
            ("cqe", "CQE - Controle de qualidade de execução"),
        ],
        string="Tipo",
        required=True,
    )
    description = fields.Text(string="Descrição")
    visits = fields.Integer(string="Visitas", default=0)
    currency_id = fields.Many2one(related="proposta_id.currency_id", store=True)
    amount = fields.Monetary(
        string="Honorários",
        currency_field="currency_id",
        required=True,
        default=0.0,
    )
