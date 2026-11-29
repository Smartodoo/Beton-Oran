from odoo import models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _is_beton_purchase_return(self):
        """Vrai si ce transfert est un retour d'achat (retour d'une réception)."""
        self.ensure_one()
        return bool(self.return_id) and self.return_id.picking_type_code == 'incoming'

    def _action_done(self):
        res = super()._action_done()
        # À la validation d'un retour d'achat, recalculer immédiatement les
        # totaux financiers du fournisseur (le crédit fournisseur se voit
        # déduire le montant des produits retournés).
        partners = self.filtered(
            lambda p: p.partner_id and p._is_beton_purchase_return()
        ).mapped('partner_id')
        if partners:
            partners._compute_beton_finance()
        return res
