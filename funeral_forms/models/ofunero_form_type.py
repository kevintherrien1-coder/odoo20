from odoo import fields, models

KINDS = [
    ('ofunero', 'Fait par le salon'),
    ('government', 'Formulaire du gouvernement'),
    ('received', "Reçu d'un tiers"),
]
# What Ofunero prints: the document itself for the funeral home's own forms, a
# sheet to copy into the official form for the government's.
LAYOUTS = [
    ('cremation_authorization', 'Autorisation de crémation'),
    ('ashes_release', 'Remise des cendres'),
    ('personal_effects', 'Inventaire des effets personnels'),
    ('embalming_authorization', 'Autorisation de thanatopraxie'),
    ('death_declaration', 'Fiche : déclaration de décès'),
    ('death_attestation', 'Fiche : attestation de décès'),
    ('simplified_transmission', 'Fiche : transmission simplifiée'),
    ('funeral_expenses_receipt', 'Fiche : reçu pour frais funéraires'),
    ('survivors_benefits', 'Fiche : prestations de survivants'),
    ('generic', 'Fiche générale'),
]
DOCUMENT_LAYOUTS = (
    'cremation_authorization', 'ashes_release', 'personal_effects', 'embalming_authorization',
)


class OfuneroFormType(models.Model):
    """A form or report of the funeral home's list, added to each case."""
    _name = 'ofunero.form.type'
    _description = 'Formulaire (liste du salon)'
    _order = 'sequence, id'

    name = fields.Char(string='Formulaire', required=True, translate=True)
    sequence = fields.Integer(string='Ordre', default=10)
    active = fields.Boolean(string='Actif', default=True)
    kind = fields.Selection(KINDS, string='Sorte', required=True, default='ofunero')
    layout = fields.Selection(
        LAYOUTS, string='Ce qu’Ofunero imprime',
        help="Le document lui-même pour un formulaire du salon ; une fiche pré-remplie à "
             "reporter dans le formulaire officiel pour un formulaire du gouvernement.")
    organization = fields.Char(string='Organisme', help="Par exemple : Directeur de l'état civil.")
    recipient = fields.Selection(
        selection=[
            ('family', 'La famille'),
            ('government', 'Le gouvernement'),
            ('funeral_home', 'Le dossier du salon'),
        ],
        string='Remis à', required=True, default='family')
    signed_by = fields.Char(
        string='Qui signe', translate=True,
        help="Tel que la famille et le personnel le lisent, par exemple : médecin, infirmière ou coroner.")
    family_signs = fields.Boolean(
        string='Le répondant signe',
        help="Pour un document du salon : le répondant signe sur place ou dans l'espace famille.")
    director_signs = fields.Boolean(string='Le salon signe')
    applies_to = fields.Selection(
        selection=[
            ('always', 'Tous les dossiers'),
            ('cremation', 'Crémation'),
            ('burial', 'Inhumation'),
            ('on_request', 'Au besoin'),
        ],
        string='Pour', required=True, default='always',
        help="« Au besoin » : le salon l'ajoute lui-même au dossier.")
    family_visible = fields.Boolean(
        string="Dans l'espace famille",
        help="Une fois prêt, le document est offert aux responsables et au répondant dans l'espace famille.")
    url = fields.Char(string='Page officielle')
    description = fields.Text(string='Pour le personnel', translate=True)
    family_description = fields.Text(string='Pour la famille', translate=True)

    def _applies_to_case(self, case):
        self.ensure_one()
        if self.applies_to == 'always':
            return True
        return self.applies_to == case.disposition_type
