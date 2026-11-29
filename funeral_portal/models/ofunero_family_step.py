"""The checklist of procedures, ticked by the family manager."""

from odoo import models
from odoo.exceptions import UserError


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    def _set_step_done(self, step, done):
        self._check_manager()
        # sudo: portal users have no access to the checklist; the manager only
        # ticks the active steps of their own deceased.
        Done = self.env['ofunero.family.step.done'].sudo()
        existing = Done.search([('deceased_id', '=', self.deceased_id.id), ('step_id', '=', step.id)])
        if not step.active:
            raise UserError(self.env._("Cette démarche n'est plus dans la liste."))
        if done and not existing:
            Done.create({
                'deceased_id': self.deceased_id.id,
                'step_id': step.id,
                'done_by_id': self.partner_id.id,
            })
        elif not done:
            existing.unlink()
