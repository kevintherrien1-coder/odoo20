from odoo import fields, models


class OfuneroFormSign(models.TransientModel):
    _name = 'ofunero.form.sign'
    _description = 'Signature d’un formulaire du dossier'

    form_id = fields.Many2one('ofunero.form', string='Document', required=True, readonly=True)
    role = fields.Selection(
        [('family', 'Le répondant, sur place'), ('director', 'Le salon')],
        string='Qui signe', required=True, readonly=True)
    name = fields.Char(string='Nom du signataire', required=True)
    relation = fields.Char(string='Lien avec le défunt')
    signature = fields.Image(string='Signature', required=True, max_width=1024, max_height=1024)

    def action_sign(self):
        self.ensure_one()
        on_site_user = self.env.user if self.role == 'family' else None
        self.form_id._sign(self.role, self.name, self.signature, relation=self.relation, on_site_user=on_site_user)
        return {'type': 'ir.actions.act_window_close'}
