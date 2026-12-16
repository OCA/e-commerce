# Copyright 2026 Tecnativa - Sergio Teruel
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import models


class PaymentTransaction(models.Model):
    _inherit = "payment.transaction"

    def _get_orders_to_confirm(self):
        """Return the quotations that the provider of these transactions confirms
        without waiting for the payment."""
        txs = self.filtered(
            lambda tx: tx.operation != "validation" and tx.provider_id.confirm_order
        )
        return txs.sale_order_ids.filtered(lambda so: so.state in ("draft", "sent"))

    def _set_pending(self, state_message=None, **kwargs):
        # Confirm the orders as soon as the transaction is set pending, so they are
        # confirmed even if the customer never reaches the confirmation page
        # (skip link, closed tab): pending transactions are never post-processed.
        txs_to_process = super()._set_pending(state_message=state_message, **kwargs)
        txs_to_process._get_orders_to_confirm().with_context(
            send_email=True
        ).action_confirm()
        return txs_to_process
