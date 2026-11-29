"""The relatives of the obituary, as edited by the family manager.

``self`` is the manager's own membership, as returned by _get_portal_member
(sudo-ed). Only the fields listed here are ever written.
"""

from odoo import api, models
from odoo.exceptions import UserError

MAX_OBITUARY_RELATIVES = 200
# A relation typed freely, or the name of a companion.
RELATION_OTHER_MAX_LENGTH = 64
COMPANION_MAX_LENGTH = 128


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    @api.model
    def _parse_obituary_relative(self, post):
        """Return the checked values of a whole relative form."""
        first_name = self._parse_family_text('first_name', post.get('first_name'))
        last_name = self._parse_family_text('last_name', post.get('last_name'))
        if not first_name or not last_name:
            raise UserError(self.env._("Indiquez le prénom et le nom."))
        relation = post.get('relation')
        Relative = self.env['ofunero.obituary.relative']
        if relation not in dict(Relative._fields['relation'].selection):
            raise UserError(self.env._("Choisissez le lien avec le défunt."))
        relation_other = ' '.join((post.get('relation_other') or '').split())
        companion_name = ' '.join((post.get('companion_name') or '').split())
        if len(relation_other) > RELATION_OTHER_MAX_LENGTH or len(companion_name) > COMPANION_MAX_LENGTH:
            raise UserError(self.env._("Un des champs est trop long."))
        return {
            'first_name': first_name,
            'last_name': last_name,
            'relation': relation,
            'relation_other': relation == 'other' and relation_other or False,
            'companion_name': companion_name or False,
            'is_predeceased': bool(post.get('is_predeceased')),
        }

    def _check_obituary_relative(self, relative):
        self._check_manager()
        if relative.deceased_id != self.deceased_id:
            raise UserError(self.env._("Ce proche n'est pas dans la liste de ce défunt."))

    def _manager_add_obituary_relative(self, post):
        self._check_manager()
        values = self._parse_obituary_relative(post)
        if len(self.deceased_id.obituary_relative_ids) >= MAX_OBITUARY_RELATIVES:
            raise UserError(self.env._("La liste est complète. Communiquez avec le salon."))
        # sudo: self is sudo-ed; the values are the checked ones and the
        # deceased is the manager's.
        return self.env['ofunero.obituary.relative'].sudo().create({
            **values, 'deceased_id': self.deceased_id.id,
        })

    def _manager_update_obituary_relative(self, relative, post):
        """Save a relative; return whether anything changed."""
        self._check_obituary_relative(relative)
        changes = self._get_changes(relative, self._parse_obituary_relative(post))
        if not changes:
            return False
        name = relative.display_name
        description = self._describe_changes(relative, changes)
        relative.write(changes)
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a modifié %(relative)s dans les proches de l'avis. %(changes)s",
            manager=self.partner_id.name, relative=name, changes=description,
        ))
        return True

    def _manager_remove_obituary_relative(self, relative):
        self._check_obituary_relative(relative)
        name = relative.display_name
        relative.unlink()
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a retiré %(relative)s des proches de l'avis.",
            manager=self.partner_id.name, relative=name,
        ))

    def _manager_move_obituary_relative(self, relative, direction):
        self._check_obituary_relative(relative)
        offsets = {'up': -1, 'down': 1}
        if direction not in offsets:
            raise UserError(self.env._("Déplacement inconnu."))
        return relative._move(offsets[direction])
