from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Not copied: a duplicate keeps the "(copy)" name that the ORM gives it.
    first_name = fields.Char(string='Prénom', copy=False)
    last_name = fields.Char(string='Nom de famille', copy=False)
    birth_name = fields.Char(string='Nom à la naissance')
    family_member_ids = fields.One2many('ofunero.family.member', 'deceased_id', string='Famille')
    obituary_relative_ids = fields.One2many(
        'ofunero.obituary.relative', 'deceased_id', string="Proches pour l'avis")

    death_declaration_ids = fields.One2many(
        'ofunero.death.declaration', 'deceased_id', string='Déclaration de décès')

    family_step_done_ids = fields.One2many(
        'ofunero.family.step.done', 'deceased_id', string='Démarches faites')

    @api.onchange('first_name', 'last_name')
    def _onchange_name_parts(self):
        self.name = self._compose_name(self.first_name, self.last_name, self.name)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('first_name') or vals.get('last_name'):
                vals['name'] = self._compose_name(
                    vals.get('first_name'), vals.get('last_name'), vals.get('name'))
        return super().create(vals_list)

    def write(self, vals):
        res = super().write(vals)
        if 'first_name' in vals or 'last_name' in vals:
            for partner in self:
                name = self._compose_name(partner.first_name, partner.last_name, partner.name)
                if partner.name != name:
                    partner.name = name
        return res

    def action_open_death_declaration(self):
        """Open the declaration of this deceased, started from their file."""
        self.ensure_one()
        Declaration = self.env['ofunero.death.declaration']
        declaration = self.death_declaration_ids or Declaration.create({
            **Declaration._get_default_values(self), 'deceased_id': self.id,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Déclaration de décès"),
            'res_model': Declaration._name,
            'res_id': declaration.id,
            'view_mode': 'form',
        }

    @api.model
    def _compose_name(self, first_name, last_name, current_name):
        """Return the name of a contact having these name parts.

        A single part never replaces an existing name: filling only the first
        name of "Jeanne Tremblay" must not drop the last name.
        """
        parts = [part.strip() for part in (first_name, last_name) if part and part.strip()]
        if len(parts) == 2 or (parts and not current_name):
            return ' '.join(parts)
        return current_name
