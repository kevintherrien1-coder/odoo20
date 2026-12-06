from odoo import fields, models


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    task_id = fields.Many2one(
        'project.task', string='Tâche', index='btree_not_null', ondelete='set null', copy=False,
        help="Tâche du dossier qui a demandé cette réservation.")
