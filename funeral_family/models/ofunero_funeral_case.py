from markupsafe import Markup, escape

from odoo import fields, models

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr

# How an obituary names each relation: (one relative, several relatives).
OBITUARY_WORDING = {
    'spouse': ("son conjoint ou sa conjointe", "son conjoint ou sa conjointe"),
    'child': ("son enfant", "ses enfants"),
    'child_in_law': ("son gendre ou sa bru", "ses gendres et brus"),
    'grandchild': ("son petit-enfant", "ses petits-enfants"),
    'great_grandchild': ("son arrière-petit-enfant", "ses arrière-petits-enfants"),
    'father': ("son père", "son père"),
    'mother': ("sa mère", "sa mère"),
    'sibling': ("son frère ou sa sœur", "ses frères et sœurs"),
    'sibling_in_law': ("son beau-frère ou sa belle-sœur", "ses beaux-frères et belles-sœurs"),
    'uncle': ("son oncle", "ses oncles"),
    'aunt': ("sa tante", "ses tantes"),
    'nephew': ("son neveu", "ses neveux"),
    'niece': ("sa nièce", "ses nièces"),
    'cousin': ("son cousin ou sa cousine", "ses cousins et cousines"),
    'friend': ("son ami ou son amie", "ses amis"),
}
# Shown where the case does not know a value yet, for the counselor to fill.
MISSING = '[à compléter]'


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    family_member_ids = fields.One2many('ofunero.family.member', 'case_id', string='Famille et proches')
    death_declaration_ids = fields.One2many('ofunero.death.declaration', 'case_id', string='Déclaration de décès')
    family_step_done_ids = fields.One2many('ofunero.family.step.done', 'case_id', string='Démarches faites')

    def _get_obituary_relatives(self):
        """Return the relatives named in the obituary, in the order of the obituary."""
        self.ensure_one()
        return self.family_member_ids.filtered('in_obituary')._sort_for_obituary()

    def action_open_death_declaration(self):
        """Open the declaration of this case, started from what the case knows."""
        self.ensure_one()
        Declaration = self.env['ofunero.death.declaration']
        declaration = self.death_declaration_ids or Declaration.create({
            **Declaration._get_default_values(self), 'case_id': self.id,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Déclaration de décès"),
            'res_model': Declaration._name,
            'res_id': declaration.id,
            'view_mode': 'form',
        }

    def action_generate_obituary(self):
        """Write a draft obituary from the case and its list of relatives.

        A starting point for the counselor, who completes and adjusts it.
        """
        for case in self:
            case.obituary_html = case._get_obituary_draft()
        return True

    def _get_obituary_draft(self):
        self.ensure_one()
        partner = self.partner_id
        sex = self.death_declaration_ids[:1].sex
        deceased_word = {'male': "est décédé", 'female': "est décédée"}.get(sex, "est décédé(e)")
        name = escape(partner._get_obituary_name())
        if partner.birth_name and partner.birth_name != partner.last_name:
            name += escape(', %s %s' % ({'male': 'né', 'female': 'née'}.get(sex, 'né(e)'), partner.birth_name))
        age = escape(self.env._("à l'âge de %s ans", self.age)) if self.birth_date else escape(MISSING)
        first_paragraph = Markup("<p>À %s, le %s, %s, %s %s.</p>") % (
            self.death_place or MISSING,
            format_date_fr(self.death_date) or MISSING,
            age,
            deceased_word,
            name,
        )
        groups = self._get_obituary_groups()
        if not groups:
            return first_paragraph
        mourners = Markup('; ').join(groups)
        second_paragraph = Markup("<p>%s laisse dans le deuil %s, ainsi que de nombreux parents et amis.</p>") % (
            partner.first_name or partner.name, mourners)
        return first_paragraph + second_paragraph

    def _get_obituary_groups(self):
        """Return one phrase per relation: "ses enfants Anne Roy (Marc Côté) et Luc Roy"."""
        groups = []
        relatives = self._get_obituary_relatives()
        for relation in dict.fromkeys(relatives.mapped('relation')):
            members = relatives.filtered(lambda member: member.relation == relation)
            names = [self._get_obituary_relative_name(member) for member in members]
            listed = names[0] if len(names) == 1 else Markup(', ').join(names[:-1]) + Markup(' et ') + names[-1]
            if relation == 'other':
                # Each one with their own relation, typed by the counselor.
                groups.extend(
                    Markup('%s, %s') % (member.relation_other or self.env._("proche"), name)
                    for member, name in zip(members, names))
                continue
            one, several = OBITUARY_WORDING[relation]
            groups.append(Markup('%s %s') % (several if len(members) > 1 else one, listed))
        return groups

    @staticmethod
    def _get_obituary_relative_name(member):
        name = escape(member.display_name)
        if member.is_predeceased:
            name = Markup('feu ') + name
        if member.companion_name:
            name += Markup(' (%s)') % member.companion_name
        return name
