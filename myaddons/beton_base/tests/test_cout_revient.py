from odoo.tests import Form, TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestCoutRevient(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        unit = cls.env.ref('uom.product_uom_unit').id

        def produit(name, cout):
            return cls.env['product.product'].create({
                'name': name, 'detailed_type': 'product', 'uom_id': unit, 'uom_po_id': unit,
                'standard_price': cout})
        cls.ciment, cls.sable = produit('Ciment T', 2), produit('Sable T', 3)
        beton = produit('Béton T', 0)

        def formule(*lignes):
            return cls.env['mrp.bom'].create({
                'product_tmpl_id': beton.product_tmpl_id.id, 'product_qty': 1,
                'bom_line_ids': [(0, 0, {'product_id': p.id, 'product_qty': q}) for p, q in lignes]})
        cls.formule = formule((cls.ciment, 100), (cls.sable, 50))
        cls.formule2 = formule((cls.ciment, 10))

    def _saisie(self):
        form = Form(self.env['beton.cout.revient'])
        form.formule_beton_id = self.formule
        self.assertEqual(len(form.matiere_ligne_ids), 2)  # affichées avant enregistrement
        self.assertEqual(form.cout_total_m3, 350)
        form.cout_transport = 30
        form.cout_maintenance = 5
        form.cout_energie = 10
        form.cout_main_oeuvre = 5
        form.prix_vente_m3 = 800
        return form.save()

    def test_rien_ne_disparait_a_lenregistrement(self):
        fiche = self._saisie()
        fiche.invalidate_recordset()
        self.assertEqual([(l.product_id, l.quantite, l.cout_unitaire, l.sous_total)
                          for l in fiche.matiere_ligne_ids],
                         [(self.ciment, 100, 2, 200), (self.sable, 50, 3, 150)])
        self.assertEqual((fiche.cout_matieres, fiche.cout_transport, fiche.cout_total_m3),
                         (350, 30, 400))
        self.assertEqual(fiche.marge_brute, 50)

    def test_modifier_garde_les_lignes_et_leurs_couts(self):
        fiche = self._saisie()
        self.ciment.standard_price = 99  # le coût saisi reste celui du jour de la fiche
        with Form(fiche) as form:
            form.cout_transport = 40
        self.assertEqual((len(fiche.matiere_ligne_ids), fiche.cout_total_m3), (2, 410))

    def test_changer_de_formule_remplace_les_lignes(self):
        fiche = self._saisie()
        with Form(fiche) as form:
            form.formule_beton_id = self.formule2
        self.assertEqual(fiche.matiere_ligne_ids.product_id, self.ciment)
        self.assertEqual((fiche.cout_matieres, fiche.cout_total_m3), (20, 70))
        self.assertFalse(self.env['beton.cout.matiere.ligne'].search([('cout_revient_id', '=', False)]))
