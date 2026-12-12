from odoo import api, fields, models

CLOSED_STATES = ('1_done', '1_canceled')


class ProjectTask(models.Model):
    _inherit = 'project.task'

    # Both are set on the task template and copied to the task created by the contract.
    staff_role_id = fields.Many2one(
        'ofunero.staff.role', string='Rôle responsable', index='btree_not_null',
        help="Une tâche du rôle Conseiller va au conseiller du dossier. Une tâche d'un autre rôle "
             "attend dans « À prendre » des employés de ce rôle, sur Ma journée.")
    auto_close = fields.Selection(
        selection=[
            ('booking', "L'opération est terminée"),
            ('obituary', "L'avis est publié"),
        ],
        string='Se ferme quand',
        help="La tâche se marque faite toute seule. Opération : la réservation de la tâche (ou, à "
             "défaut, du type demandé sur le dossier) est complétée ou finie. Vide : à cocher à la main.")

    def _ofunero_mark_done(self):
        """Close the open tasks; sudo: the event can come from a user without project rights."""
        tasks = self.sudo().filtered(lambda t: t.state not in CLOSED_STATES)
        if tasks:
            tasks.write({'state': '1_done'})
            for task in tasks:
                reason = dict(self._fields['auto_close']._description_selection(self.env)).get(task.auto_close)
                task.message_post(body=self.env._("Fermée automatiquement : %s.", reason))
        return tasks

    @api.model
    def _ofunero_auto_close(self, kind, cases):
        """Close the open tasks of these cases that wait for this event."""
        tasks = self.sudo().search([
            ('case_id', 'in', cases.ids), ('auto_close', '=', kind),
            ('state', 'not in', CLOSED_STATES), ('is_template', '=', False),
        ])
        return tasks._ofunero_mark_done()

    def _ofunero_bookings_over(self):
        """True when the task has an operation and every one of them is done or ended."""
        self.ensure_one()
        now = fields.Datetime.now()
        bookings = self.booking_ids or (self.booking_event_type and self.case_id.operation_ids.filtered(
            lambda b: b.event_type == self.booking_event_type))
        bookings = (bookings or self.env['ofunero.room.booking']).filtered(lambda b: b.state != 'cancelled')
        return bool(bookings) and all(
            b.state == 'done' or (b.event_type != 'transfer' and (b.date_end or b.date_start) <= now)
            for b in bookings)

    @api.model
    def _cron_auto_close_bookings(self, cases=None):
        domain = [('auto_close', '=', 'booking'), ('state', 'not in', CLOSED_STATES),
                  ('is_template', '=', False), ('case_id', '!=', False)]
        if cases is not None:
            domain.append(('case_id', 'in', cases.ids))
        tasks = self.sudo().search(domain)
        return tasks.filtered(lambda t: t._ofunero_bookings_over())._ofunero_mark_done()
