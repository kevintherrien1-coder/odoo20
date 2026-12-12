from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    trust_retention_rate = fields.Float(
        string='Part non déposée (%)', default=10.0,
        help="Part de chaque somme perçue que le vendeur garde au lieu de la déposer en "
             "fidéicommis : au plus 10 % du montant perçu pour les biens et services non "
             "fournis (Loi sur les arrangements de services funéraires et de sépulture, art. 21).")
    trust_default_days = fields.Integer(
        string='Défaut de paiement après (jours)', default=60,
        help="Un versement impayé depuis ce nombre de jours met le contrat en défaut.")
    trust_manager_id = fields.Many2one(
        'res.users', string='Responsable du fidéicommis', domain="[('share', '=', False)]",
        help="Reçoit les rappels d'argent du fidéicommis : bordereau de dépôt à préparer, "
             "remboursement, défaut de paiement, solde à réclamer. Vide : le conseiller du dossier.")
    trust_depositary_id = fields.Many2one(
        'ofunero.trust.depositary', string='Dépositaire par défaut',
        domain="[('company_id', '=', id)]")

    @api.constrains('trust_retention_rate')
    def _check_trust_retention_rate(self):
        for company in self:
            if not 0 <= company.trust_retention_rate <= 10:
                raise ValidationError(self.env._(
                    "La part non déposée doit être entre 0 et 10 % (art. 21 de la loi)."))
