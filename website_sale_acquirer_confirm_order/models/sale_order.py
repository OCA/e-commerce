# Copyright 2026 Binhex - Edilio Escalona Almira
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def _send_payment_succeeded_for_order_mail(self):
        # The orders that a pending payment confirms get the order confirmation
        # instead, as in core when a payment confirms an order. The payment email
        # would tell the customer that the order waits for the payment.
        pending_txs = self.transaction_ids.filtered(lambda tx: tx.state == "pending")
        orders = self - pending_txs._get_orders_to_confirm()
        return super(SaleOrder, orders)._send_payment_succeeded_for_order_mail()
