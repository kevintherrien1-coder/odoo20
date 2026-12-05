"""The obituary, as approved by the family manager.

``self`` is the manager's own membership, as returned by _get_portal_member
(sudo-ed). The family does not edit the obituary: it approves it, or tells the
funeral home what to change.
"""

from odoo import fields, models
from odoo.exceptions import UserError

APPROVAL_NOTE_MAX_LENGTH = 1000


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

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
