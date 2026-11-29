import logging

from odoo import _, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

_logger = logging.getLogger(__name__)


class ResCompany(models.Model):
    _inherit = 'res.company'

    beton_auto_validate_deliveries = fields.Boolean(
        string="Valider automatiquement les livraisons",
        help="À la confirmation d'une vente, la livraison créée est validée "
             "automatiquement, pour toute la quantité commandée.")
    beton_auto_validate_receipts = fields.Boolean(
        string="Valider automatiquement les réceptions",
        help="À la confirmation d'un achat, la réception créée est validée "
             "automatiquement, pour toute la quantité commandée.")


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    beton_auto_validate_deliveries = fields.Boolean(
        related='company_id.beton_auto_validate_deliveries', readonly=False)
    beton_auto_validate_receipts = fields.Boolean(
        related='company_id.beton_auto_validate_receipts', readonly=False)


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _beton_auto_validate(self, kind):
        """Valide les transferts pour toute la quantité demandée, si la société
        l'a activé : `kind` = 'delivery' (vente confirmée, option « livraisons »)
        ou 'receipt' (achat confirmé, option « réceptions »). Ne bloque jamais la confirmation du bon : en cas
        d'impossibilité (article suivi par lot / n° de série, assistant
        demandé…), le transfert reste à valider et un message l'explique."""
        for picking in self:
            if picking.state in ('done', 'cancel'):
                continue
            company = picking.company_id
            enabled = (company.beton_auto_validate_deliveries if kind == 'delivery'
                       else company.beton_auto_validate_receipts)
            if not enabled:
                continue
            try:
                with self.env.cr.savepoint():
                    if picking.state == 'draft':
                        picking.action_confirm()
                    if picking.state != 'assigned':
                        picking.action_assign()
                    moves = picking.move_ids.filtered(
                        lambda m: m.state not in ('done', 'cancel'))
                    tracked = moves.filtered(lambda m: m.has_tracking != 'none')
                    if tracked:
                        raise UserError(_(
                            "article(s) suivi(s) par lot / n° de série : %s",
                            ', '.join(tracked.product_id.mapped('display_name'))))
                    for move in moves:
                        if float_compare(move.quantity, move.product_uom_qty,
                                         precision_rounding=move.product_uom.rounding) < 0:
                            move.quantity = move.product_uom_qty
                    moves.picked = True
                    picking.with_context(
                        skip_backorder=True, picking_ids_not_to_backorder=picking.ids,
                        skip_sms=True, skip_immediate=True,
                    ).button_validate()
                    if picking.state != 'done':
                        raise UserError(_("une confirmation manuelle est demandée"))
            except Exception as error:  # le bon reste confirmé, transfert à valider
                _logger.info("Validation automatique de %s impossible : %s",
                             picking.name, error)
                picking.message_post(body=_(
                    "Validation automatique impossible : %s. "
                    "Validez ce transfert manuellement.", error))
