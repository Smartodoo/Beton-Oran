from odoo import api, fields, models, _


class BetonAlerteReappro(models.Model):
    _name = 'beton.alerte.reappro'
    _description = "Alerte de réapprovisionnement"
    _inherit = ['mail.thread']
    _order = 'state, date_alerte desc, id desc'

    name = fields.Char(
        string="Référence", default=lambda self: _('Nouveau'),
        copy=False, readonly=True, index=True,
    )
    product_tmpl_id = fields.Many2one(
        'product.template', string="Produit", required=True,
        ondelete='cascade', index=True, tracking=True,
    )
    classification_produit = fields.Selection(
        related='product_tmpl_id.classification_produit',
        string="Classification", store=True, readonly=True,
    )
    emplacement_beton = fields.Selection(
        related='product_tmpl_id.emplacement_beton',
        string="Emplacement", store=True, readonly=True,
    )
    uom_id = fields.Many2one(
        related='product_tmpl_id.uom_id', string="Unité", readonly=True,
    )
    qte_disponible = fields.Float(
        string="Quantité disponible", digits='Product Unit of Measure',
        readonly=True, tracking=True,
        help="Quantité disponible (tous emplacements) au dernier contrôle.",
    )
    seuil_minimum = fields.Float(
        string="Seuil minimum", digits='Product Unit of Measure', readonly=True,
    )
    qte_a_commander = fields.Float(
        string="Quantité à commander", digits='Product Unit of Measure',
        compute='_compute_qte_a_commander', store=True, readonly=True,
        help="Seuil minimum - quantité disponible (jamais négatif).",
    )
    date_alerte = fields.Datetime(
        string="Date d'alerte", default=fields.Datetime.now, readonly=True,
    )
    date_resolution = fields.Datetime(string="Date de résolution", readonly=True)
    state = fields.Selection([
        ('alerte', 'En alerte'),
        ('resolu', 'Résolu'),
    ], string="État", default='alerte', required=True, tracking=True)
    company_id = fields.Many2one(
        'res.company', string="Société",
        default=lambda self: self.env.company,
    )

    @api.depends('seuil_minimum', 'qte_disponible')
    def _compute_qte_a_commander(self):
        for rec in self:
            rec.qte_a_commander = max((rec.seuil_minimum or 0.0) - (rec.qte_disponible or 0.0), 0.0)

    @api.depends('name', 'product_tmpl_id')
    def _compute_display_name(self):
        for rec in self:
            if rec.product_tmpl_id:
                rec.display_name = '%s — %s' % (rec.name or '', rec.product_tmpl_id.name)
            else:
                rec.display_name = rec.name or _('Nouveau')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == _('Nouveau'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'beton.alerte.reappro') or _('Nouveau')
        return super().create(vals_list)

    def action_marquer_resolu(self):
        self.write({'state': 'resolu', 'date_resolution': fields.Datetime.now()})

    def action_reactiver(self):
        self.write({'state': 'alerte', 'date_resolution': False})

    @api.model
    def _cron_sync_alertes_reappro(self):
        """Synchronise les alertes de réapprovisionnement.

        Pour chaque produit ayant un seuil minimum (qty_minimum > 0) :
        - si la quantité disponible <= seuil : ouvre (ou met à jour) une alerte
          active ; jamais de doublon (une seule alerte 'alerte' par produit) ;
        - sinon : marque l'alerte active éventuelle comme 'résolu'.
        """
        Template = self.env['product.template']
        templates = Template.search([('qty_minimum', '>', 0)])
        now = fields.Datetime.now()
        for tmpl in templates:
            qty_available = sum(tmpl.product_variant_ids.mapped('qty_available'))
            seuil = tmpl.qty_minimum
            alerte = self.search([
                ('product_tmpl_id', '=', tmpl.id),
                ('state', '=', 'alerte'),
            ], limit=1)
            if qty_available <= seuil:
                if alerte:
                    alerte.write({'qte_disponible': qty_available, 'seuil_minimum': seuil})
                else:
                    self.create({
                        'product_tmpl_id': tmpl.id,
                        'qte_disponible': qty_available,
                        'seuil_minimum': seuil,
                        'date_alerte': now,
                        'state': 'alerte',
                    })
            elif alerte:
                alerte.write({
                    'state': 'resolu',
                    'date_resolution': now,
                    'qte_disponible': qty_available,
                })
