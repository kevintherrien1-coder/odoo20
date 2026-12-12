from odoo import api, fields, models, tools
from odoo.tools import format_date
from odoo.tools import SQL

# The id of a line must stay the same between two reads (selection, opened record, pager):
# it is built from the source ids, with the kind of line in the three low bits.
#   0: open task and one of its assignees    ((task_id << 20) + user_id) * 8
#   1: open task without assignee            task_id * 8 + 1
#   2: employee shift of an operation        shift_id * 8 + 2
#   3: operation without employee shift      booking_id * 8 + 3
#   4: open activity                         activity_id * 8 + 4
# A user id stays below 2**20 (one million users), so two assignees never share an id.


class OfuneroWorkItem(models.Model):
    _name = 'ofunero.work.item'
    _description = 'Élément du tableau du jour'
    _order = 'date, case_id, id'
    _auto = False

    item_type = fields.Selection(
        [('task', 'Tâche'), ('transfer', 'Transfert'), ('operation', 'Opération'), ('activity', 'Rappel')],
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
    activity_id = fields.Many2one('mail.activity', string='Rappel', readonly=True)
    activity_type_id = fields.Many2one('mail.activity.type', string='Type de rappel', readonly=True)
    event_type = fields.Selection(
        selection=lambda self: self.env['ofunero.room.booking']._fields['event_type']._description_selection(self.env),
        string="Type d'opération", readonly=True)
    when = fields.Char(string='Quand', compute='_compute_when')
    to_take = fields.Boolean(
        string='À prendre', compute='_compute_to_take', search='_search_to_take',
        help="Sans responsable, pour un rôle de l'employé connecté.")
    is_late = fields.Boolean(string='En retard', readonly=True)
    open_slot = fields.Boolean(string='À combler', readonly=True)
    company_id = fields.Many2one('res.company', string='Société', readonly=True)

    @api.depends_context('tz')
    @api.depends('date', 'item_type')
    def _compute_when(self):
        """« 15 h 00 » today, « 6 déc., 15 h 00 » another day; a reminder is for its day, no hour."""
        today = fields.Date.context_today(self)
        for item in self:
            if not item.date:
                item.when = False
                continue
            local = fields.Datetime.context_timestamp(item, item.date)
            day = self.env._("Aujourd'hui") if local.date() == today else format_date(self.env, local.date(), date_format='d MMM')
            if item.item_type == 'activity':
                item.when = day
            else:
                hour = '%d h %02d' % (local.hour, local.minute)
                item.when = hour if local.date() == today else '%s, %s' % (day, hour)

    def _my_role_ids(self):
        # sudo: an employee without HR rights cannot read hr.employee, only their own roles are read.
        employees = self.env['hr.employee'].sudo().search([('user_id', '=', self.env.uid)])
        return employees.funeral_role_ids.ids

    @api.depends_context('uid')
    @api.depends('user_id', 'role_id')
    def _compute_to_take(self):
        roles = self._my_role_ids()
        for item in self:
            item.to_take = not item.user_id and item.role_id.id in roles

    def _search_to_take(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            return NotImplemented
        domain = [('user_id', '=', False), ('role_id', 'in', self._my_role_ids())]
        return domain if (operator == '=') == value else ['!', *domain]

    def init(self):
        # Models are set up one by one: the task columns of this module may not exist yet.
        if not tools.sql.column_exists(self.env.cr, 'project_task', 'staff_role_id'):
            self.env['project.task']._auto_init()
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute(SQL("""
            CREATE OR REPLACE VIEW %(table)s AS (
              -- is_late is evaluated when the view is read (dates are naive UTC). A reminder
              -- is due for its whole day: it is late from the next day on.
              SELECT item.*, COALESCE(item.late_from < (now() AT TIME ZONE 'UTC'), FALSE) AS is_late
                FROM (
                -- Open case tasks, one line per assignee. Templates (and sub-tasks of a
                -- template), archived and closed tasks are left out.
                WITH open_task AS (
                    SELECT t.id, t.name, t.case_id, t.date_deadline, t.company_id, t.staff_role_id
                      FROM project_task t
                 LEFT JOIN project_task parent ON parent.id = t.parent_id
                     WHERE t.case_id IS NOT NULL
                       AND t.active
                       AND t.is_template IS NOT TRUE
                       AND parent.is_template IS NOT TRUE
                       AND t.state NOT IN ('1_done', '1_canceled')
                ),
                -- A transfer stays until it is marked done (late from its start). Another
                -- operation (exposition, ceremony) is never late: it leaves the board the day
                -- after its end. Its manager is the case advisor when nobody real was set.
                operation AS (
                    SELECT b.id, b.name, b.case_id,
                           CASE WHEN b.user_id IS NULL OR b.user_id = %(robot)s THEN c.user_id
                                ELSE b.user_id END AS user_id,
                           b.date_start, b.date_end, b.event_type, c.company_id,
                           CASE WHEN b.event_type = 'transfer' AND b.state = 'confirmed' THEN b.date_start END AS late_from
                      FROM ofunero_room_booking b
                      JOIN ofunero_funeral_case c ON c.id = b.case_id
                     WHERE b.state IN ('confirmed', 'in_progress')
                       AND (b.event_type = 'transfer'
                            OR COALESCE(b.date_end, b.date_start) >= date_trunc('day', now() AT TIME ZONE 'UTC'))
                ),
                -- Documents linked to a case: the case itself and every model with a stored case_id.
                case_document AS (
                    %(case_documents)s
                )
                SELECT ((t.id::bigint << 20) + rel.user_id) * 8 AS id,
                       'task' AS item_type, t.name, t.case_id, rel.user_id,
                       NULL::integer AS employee_id, t.staff_role_id AS role_id,
                       t.date_deadline AS date, t.date_deadline AS date_end,
                       t.id AS task_id, NULL::integer AS booking_id, NULL::integer AS shift_id,
                       NULL::varchar AS event_type, FALSE AS open_slot, t.company_id,
                       NULL::integer AS activity_id, NULL::integer AS activity_type_id,
                       t.date_deadline AS late_from
                  FROM open_task t
                  JOIN project_task_user_rel rel ON rel.task_id = t.id
            UNION ALL
                SELECT t.id::bigint * 8 + 1,
                       'task', t.name, t.case_id, NULL,
                       NULL, t.staff_role_id,
                       t.date_deadline, t.date_deadline,
                       t.id, NULL, NULL,
                       NULL, FALSE, t.company_id,
                       NULL, NULL, t.date_deadline
                  FROM open_task t
                 WHERE NOT EXISTS (SELECT 1 FROM project_task_user_rel rel WHERE rel.task_id = t.id)
            UNION ALL
                -- Employee shifts of the operations; an empty one is a slot to fill.
                SELECT s.id::bigint * 8 + 2,
                       CASE WHEN o.event_type = 'transfer' THEN 'transfer' ELSE 'operation' END,
                       o.name, o.case_id, s.user_id,
                       s.employee_id, s.role_id,
                       s.date_start, s.date_end,
                       NULL, o.id, s.id,
                       o.event_type, s.employee_id IS NULL, o.company_id,
                       NULL, NULL, CASE WHEN o.late_from IS NOT NULL THEN s.date_start END
                  FROM operation o
                  JOIN ofunero_shift s ON s.booking_id = o.id AND s.resource_type = 'employee'
            UNION ALL
                -- An operation without employee shift falls to its manager.
                SELECT o.id::bigint * 8 + 3,
                       CASE WHEN o.event_type = 'transfer' THEN 'transfer' ELSE 'operation' END,
                       o.name, o.case_id, o.user_id,
                       NULL, NULL,
                       o.date_start, o.date_end,
                       NULL, o.id, NULL,
                       o.event_type, FALSE, o.company_id,
                       NULL, NULL, o.late_from
                  FROM operation o
                 WHERE NOT EXISTS (
                     SELECT 1 FROM ofunero_shift s WHERE s.booking_id = o.id AND s.resource_type = 'employee')
            UNION ALL
                -- Open activities (reminders, automatic alerts). Those of a case or of one of its
                -- documents are for everyone; the others only for their user (see ir.access).
                SELECT a.id::bigint * 8 + 4,
                       'activity', COALESCE(NULLIF(a.summary, ''), a.res_name), d.case_id, a.user_id,
                       NULL, NULL,
                       -- Due date at midnight in the time zone of its user, stored as naive UTC.
                       (a.date_deadline::timestamp AT TIME ZONE COALESCE(a.user_tz, 'UTC')) AT TIME ZONE 'UTC', NULL,
                       NULL, NULL, NULL,
                       NULL, FALSE, c.company_id,
                       a.id, a.activity_type_id,
                       ((a.date_deadline + 1)::timestamp AT TIME ZONE COALESCE(a.user_tz, 'UTC')) AT TIME ZONE 'UTC'
                  FROM mail_activity a
             LEFT JOIN case_document d ON d.res_model = a.res_model AND d.res_id = a.res_id
             LEFT JOIN ofunero_funeral_case c ON c.id = d.case_id
                 WHERE a.active
                ) item
            )
        """, table=SQL.identifier(self._table), case_documents=self._case_documents_query(),
            robot=self.env.ref('base.user_root').id))

    def _case_documents_query(self):
        """(res_model, res_id, case_id) of the documents that can carry an activity of a case.

        Read from the registry when the view is created: a module installed later that adds
        such a document needs an update of funeral_staffing to show its activities.
        """
        queries = [SQL(
            "SELECT 'ofunero.funeral.case'::varchar AS res_model, id AS res_id, id AS case_id "
            "FROM ofunero_funeral_case")]
        for model_name in sorted(self.env.registry):
            model = self.env[model_name]
            field = model._fields.get('case_id')
            if (model._abstract or model._transient or not model._auto or 'activity_ids' not in model._fields
                    or not field or field.type != 'many2one' or field.comodel_name != 'ofunero.funeral.case'
                    or not field.store):
                continue
            queries.append(SQL(
                "SELECT %s::varchar, id, case_id FROM %s WHERE case_id IS NOT NULL",
                model_name, SQL.identifier(model._table)))
        return SQL(" UNION ALL ").join(queries)

    def action_open_source(self):
        """Open the task, the operation or the document of the reminder: assignment is done there."""
        self.ensure_one()
        if self.activity_id:
            return self.activity_id.action_open_document()
        record = self.task_id or self.booking_id
        return {
            'type': 'ir.actions.act_window',
            'res_model': record._name,
            'res_id': record.id,
            'views': [(False, 'form')],
            'target': 'current',
        }

    def action_activity_done(self):
        """Mark the reminders of the lines as done, with the rights of the user."""
        self.activity_id.action_done()
        return True
