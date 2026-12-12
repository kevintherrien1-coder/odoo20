from odoo import fields, models, tools
from odoo.tools import SQL

# The id of a line must stay the same between two reads (selection, opened record, pager):
# it is built from the source ids, with the kind of line in the two low bits.
#   0: open task and one of its assignees    ((task_id << 20) + user_id) * 4
#   1: open task without assignee            task_id * 4 + 1
#   2: employee shift of an operation        shift_id * 4 + 2
#   3: operation without employee shift      booking_id * 4 + 3
# A user id stays below 2**20 (one million users), so two assignees never share an id.


class OfuneroWorkItem(models.Model):
    _name = 'ofunero.work.item'
    _description = 'Élément du tableau du jour'
    _order = 'date, case_id, id'
    _auto = False

    item_type = fields.Selection(
        [('task', 'Tâche'), ('transfer', 'Transfert'), ('operation', 'Opération')],
        string='Type', readonly=True)
    name = fields.Char(string='Élément', readonly=True)
    case_id = fields.Many2one('ofunero.funeral.case', string='Dossier funéraire', readonly=True)
    user_id = fields.Many2one('res.users', string='Responsable', readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employé', readonly=True)
    role_id = fields.Many2one('ofunero.staff.role', string='Rôle', readonly=True)
    date = fields.Datetime(string='Date', readonly=True)
    date_end = fields.Datetime(string='Fin', readonly=True)
    task_id = fields.Many2one('project.task', string='Tâche', readonly=True)
    booking_id = fields.Many2one('ofunero.room.booking', string='Opération', readonly=True)
    shift_id = fields.Many2one('ofunero.shift', string='Poste', readonly=True)
    event_type = fields.Selection(
        selection=lambda self: self.env['ofunero.room.booking']._fields['event_type']._description_selection(self.env),
        string="Type d'opération", readonly=True)
    is_late = fields.Boolean(string='En retard', readonly=True)
    open_slot = fields.Boolean(string='À combler', readonly=True)
    company_id = fields.Many2one('res.company', string='Société', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(SQL("""
            CREATE OR REPLACE VIEW %(table)s AS (
              -- is_late is evaluated when the view is read (dates are naive UTC).
              SELECT item.*, COALESCE(item.date < (now() AT TIME ZONE 'UTC'), FALSE) AS is_late
                FROM (
                -- Open case tasks, one line per assignee. Templates (and sub-tasks of a
                -- template), archived and closed tasks are left out.
                WITH open_task AS (
                    SELECT t.id, t.name, t.case_id, t.date_deadline, t.company_id
                      FROM project_task t
                 LEFT JOIN project_task parent ON parent.id = t.parent_id
                     WHERE t.case_id IS NOT NULL
                       AND t.active
                       AND t.is_template IS NOT TRUE
                       AND parent.is_template IS NOT TRUE
                       AND t.state NOT IN ('1_done', '1_canceled')
                ),
                operation AS (
                    SELECT b.id, b.name, b.case_id, b.user_id, b.date_start, b.date_end, b.event_type,
                           c.company_id
                      FROM ofunero_room_booking b
                      JOIN ofunero_funeral_case c ON c.id = b.case_id
                     WHERE b.state = 'confirmed'
                )
                SELECT ((t.id::bigint << 20) + rel.user_id) * 4 AS id,
                       'task' AS item_type, t.name, t.case_id, rel.user_id,
                       NULL::integer AS employee_id, NULL::integer AS role_id,
                       t.date_deadline AS date, t.date_deadline AS date_end,
                       t.id AS task_id, NULL::integer AS booking_id, NULL::integer AS shift_id,
                       NULL::varchar AS event_type, FALSE AS open_slot, t.company_id
                  FROM open_task t
                  JOIN project_task_user_rel rel ON rel.task_id = t.id
            UNION ALL
                SELECT t.id::bigint * 4 + 1,
                       'task', t.name, t.case_id, NULL,
                       NULL, NULL,
                       t.date_deadline, t.date_deadline,
                       t.id, NULL, NULL,
                       NULL, FALSE, t.company_id
                  FROM open_task t
                 WHERE NOT EXISTS (SELECT 1 FROM project_task_user_rel rel WHERE rel.task_id = t.id)
            UNION ALL
                -- Employee shifts of the operations; an empty one is a slot to fill.
                SELECT s.id::bigint * 4 + 2,
                       CASE WHEN o.event_type = 'transfer' THEN 'transfer' ELSE 'operation' END,
                       o.name, o.case_id, s.user_id,
                       s.employee_id, s.role_id,
                       s.date_start, s.date_end,
                       NULL, o.id, s.id,
                       o.event_type, s.employee_id IS NULL, o.company_id
                  FROM operation o
                  JOIN ofunero_shift s ON s.booking_id = o.id AND s.resource_type = 'employee'
            UNION ALL
                -- An operation without employee shift falls to its manager.
                SELECT o.id::bigint * 4 + 3,
                       CASE WHEN o.event_type = 'transfer' THEN 'transfer' ELSE 'operation' END,
                       o.name, o.case_id, o.user_id,
                       NULL, NULL,
                       o.date_start, o.date_end,
                       NULL, o.id, NULL,
                       o.event_type, FALSE, o.company_id
                  FROM operation o
                 WHERE NOT EXISTS (
                     SELECT 1 FROM ofunero_shift s WHERE s.booking_id = o.id AND s.resource_type = 'employee')
                ) item
            )
        """, table=SQL.identifier(self._table)))

    def action_open_source(self):
        """Open the task or the operation of the line: assignment is done there."""
        self.ensure_one()
        record = self.task_id or self.booking_id
        return {
            'type': 'ir.actions.act_window',
            'res_model': record._name,
            'res_id': record.id,
            'views': [(False, 'form')],
            'target': 'current',
        }
