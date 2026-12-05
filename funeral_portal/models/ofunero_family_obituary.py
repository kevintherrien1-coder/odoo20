"""The relatives of the obituary, as edited by the family manager.

``self`` is the manager's own membership, as returned by _get_portal_member
(sudo-ed). Only the fields listed here are ever written.
"""

from odoo import api, fields, models
from odoo.exceptions import UserError

MAX_OBITUARY_RELATIVES = 200
# A relation typed freely, or the name of a companion.
RELATION_OTHER_MAX_LENGTH = 64
COMPANION_MAX_LENGTH = 128
APPROVAL_NOTE_MAX_LENGTH = 1000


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
        if relation not in dict(self._fields['relation'].selection):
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
        if relative.case_id != self.case_id or not relative.in_obituary:
            raise UserError(self.env._("Ce proche n'est pas dans la liste de ce défunt."))

    def _manager_add_obituary_relative(self, post):
        self._check_manager()
        values = self._parse_obituary_relative(post)
        if len(self.case_id.family_member_ids.filtered('in_obituary')) >= MAX_OBITUARY_RELATIVES:
            raise UserError(self.env._("La liste est complète. Communiquez avec le salon."))
        # sudo: self is sudo-ed; the values are the checked ones and the
        # case is the manager's. No contact: only named in the obituary.
        return self.sudo().create({
            **values, 'case_id': self.case_id.id, 'in_obituary': True,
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
        if relative.partner_id or relative.portal_role != 'none':
            # A relative with access stays in the family, out of the obituary.
            relative.in_obituary = False
        else:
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

    # Approval of the obituary text

    def _check_obituary_approval_open(self):
        self._check_manager()
        if self.case_id.obituary_approval_state not in ('requested', 'changes'):
            raise UserError(self.env._("Le salon ne demande pas d'approbation pour le moment."))

    def _manager_approve_obituary(self):
        self._check_obituary_approval_open()
        case = self.case_id
        # The family's approval publishes the obituary (choice of the funeral
        # home, 2026-12-01); before the death it stays hidden from the public.
        case.write({
            'obituary_approval_state': 'approved',
            'obituary_approval_date': fields.Datetime.now(),
            'obituary_approved_by_id': self.partner_id.id,
            'obituary_approval_note': False,
            'obituary_published': True,
        })
        self._log_family_change(self.env._(
            "Portail famille : %s a approuvé l'avis de décès, qui est publié.", self.partner_id.name))
        self._ask_funeral_home(
            self.env._("Avis approuvé et publié par la famille"),
            self.env._("%s a approuvé l'avis : il est publié.", self.partner_id.name),
        )

    def _manager_request_obituary_changes(self, note):
        self._check_obituary_approval_open()
        note = (note or '').strip()
        if not 0 < len(note) <= APPROVAL_NOTE_MAX_LENGTH:
            raise UserError(self.env._(
                "Décrivez les changements en %s caractères au maximum.", APPROVAL_NOTE_MAX_LENGTH))
        self.case_id.write({
            'obituary_approval_state': 'changes',
            'obituary_approval_date': fields.Datetime.now(),
            'obituary_approved_by_id': self.partner_id.id,
            'obituary_approval_note': note,
        })
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s demande des changements à l'avis : %(note)s",
            manager=self.partner_id.name, note=note,
        ))
        self._ask_funeral_home(
            self.env._("Avis : changements demandés par la famille"),
            self.env._("%(manager)s demande : %(note)s", manager=self.partner_id.name, note=note),
        )
