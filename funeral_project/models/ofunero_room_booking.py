from odoo import api, fields, models


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    task_id = fields.Many2one(
        'project.task', string='Tâche', index='btree_not_null', ondelete='set null', copy=False,
        help="Tâche du dossier qui a demandé cette réservation.")

    @api.model_create_multi
    def create(self, vals_list):
        bookings = super().create(vals_list)
        bookings._update_task_deadlines()
        return bookings

    def write(self, vals):
        result = super().write(vals)
        if {'date_start', 'state', 'event_type', 'case_id', 'task_id'} & set(vals):
            self._update_task_deadlines()
        return result

    def _update_task_deadlines(self):
        # A ceremony moves every deadline counted from it, an operation those of its task.
        self.env['project.task']._update_case_deadlines(self.case_id, ['ceremony', 'own_booking'])
