from odoo import api, fields, models


class ProjectTask(models.Model):
    _inherit = 'project.task'

    case_id = fields.Many2one(
        related='project_id.case_id', store=True, index='btree_not_null', string='Dossier funéraire')
    booking_event_type = fields.Selection(
        selection=lambda self: self.env['ofunero.room.booking']._fields['event_type']._description_selection(self.env),
        string='Réservation à planifier',
        help="Sur un modèle de tâche : la tâche créée par le contrat montre « Planifier la réservation », "
             "qui ouvre une réservation de ce type pour le dossier.")
    booking_ids = fields.One2many('ofunero.room.booking', 'task_id', string='Réservations')
    booking_count = fields.Integer(string='Nombre de réservations', compute='_compute_booking_count')

    @api.depends('booking_ids.state')
    def _compute_booking_count(self):
        for task in self:
            task.booking_count = len(task.booking_ids.filtered(lambda booking: booking.state == 'confirmed'))

    def action_plan_booking(self):
        """Open a new booking of the requested type for the case of the task."""
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_room.ofunero_room_booking_action')
        action.update({
            'views': [(False, 'form')],
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_case_id': self.case_id.id,
                'default_event_type': self.booking_event_type,
                'default_task_id': self.id,
                'default_user_id': (self.user_ids[:1] or self.env.user).id,
            },
        })
        return action

    def action_view_bookings(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_room.ofunero_room_booking_action')
        action.update({
            'domain': [('task_id', '=', self.id)],
            'context': {'default_case_id': self.case_id.id, 'default_task_id': self.id,
                        'default_event_type': self.booking_event_type},
        })
        if len(self.booking_ids) == 1:
            action.update({'views': [(False, 'form')], 'view_mode': 'form', 'res_id': self.booking_ids.id})
        return action
