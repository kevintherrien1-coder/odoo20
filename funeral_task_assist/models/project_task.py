from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tools import format_datetime

CLOSED_STATES = ('1_done', '1_canceled')

ASSIST_STEPS = [
    # Family
    ('declaration_fill', 'Faire remplir la déclaration de décès par la famille'),
    ('declaration_validate', 'Vérifier et valider la déclaration de décès'),
    ('declaration_transmit', "Transmettre la déclaration au Directeur de l'état civil"),
    ('family_access', "Donner accès à l'espace famille"),
    ('meeting_schedule', 'Fixer la rencontre avec la famille'),
    ('services_summary', 'Envoyer le récapitulatif des services à la famille'),
    # Operations
    ('book_operation', "Réserver l'opération"),
    ('staff_operation', "Assigner l'équipe de l'opération"),
    ('open_operation', "Noter sur l'opération"),
    # Forms
    ('form', 'Formulaire à faire signer ou remettre'),
    # Obituary
    ('obituary_edit', "Rédiger l'avis de décès"),
    ('obituary_approval', "Faire approuver l'avis par la famille"),
    ('obituary_publish', "Publier l'avis de décès"),
    ('obituary_hours', "Afficher les heures sur l'avis"),
    # Elsewhere
    ('purchase', 'Commander au fournisseur'),
    ('manual', 'À faire, puis marquer fait'),
]
# What the main button of each step says; a step without one only has « Marquer fait ».
ASSIST_BUTTONS = {
    'declaration_fill': "Envoyer la déclaration à la famille",
    'declaration_validate': "Vérifier et valider",
    'declaration_transmit': "Préparer pour l'état civil",
    'family_access': "Inviter le responsable de la famille",
    'meeting_schedule': "Fixer la rencontre",
    'services_summary': "Envoyer le récapitulatif",
    'book_operation': "Réserver",
    'staff_operation': "Assigner l'équipe",
    'open_operation': "Ouvrir l'opération",
    'form': "Ouvrir le formulaire",
    'obituary_edit': "Rédiger l'avis",
    'obituary_approval': "Demander l'approbation",
    'obituary_publish': "Publier l'avis",
    'obituary_hours': "Choisir les heures affichées",
    'purchase': "Commander",
}
# Steps that tick themselves; the others are marked done by hand once the work is done.
AUTO_STEPS = {
    'declaration_fill', 'declaration_validate', 'declaration_transmit', 'family_access',
    'meeting_schedule', 'services_summary', 'book_operation', 'staff_operation', 'form',
    'obituary_edit', 'obituary_approval', 'obituary_publish', 'obituary_hours',
}
# Operations shown to the family in the summary: not the work behind the scenes.
SUMMARY_EXCLUDED_EVENTS = ('transfer', 'preparation')


class ProjectTask(models.Model):
    _inherit = 'project.task'

    assist_step = fields.Selection(
        ASSIST_STEPS, string='Étape assistée',
        help="Sur une sous-tâche d'un modèle : la tâche montre un bouton qui fait cette étape ou "
             "ouvre l'écran où la faire. La plupart se cochent toutes seules.")
    assist_event_type = fields.Selection(
        selection=lambda self: self.env['ofunero.room.booking']._fields['event_type']._description_selection(self.env),
        string="Opération visée",
        help="Pour une étape d'opération : le type d'opération. Vide : celui de la tâche principale.")
    assist_form_type_id = fields.Many2one(
        'ofunero.form.type', string='Formulaire visé', help="Pour une étape « Formulaire ».")
    assist_sent_date = fields.Datetime(string='Envoyée à la famille le', copy=False, readonly=True)
    assist_next_id = fields.Many2one(
        'project.task', string='Prochaine étape', compute='_compute_assist_next')
    assist_next_label = fields.Char(string='Prochaine étape', compute='_compute_assist_next')
    assist_next_step = fields.Selection(ASSIST_STEPS, compute='_compute_assist_next')
    assist_button_label = fields.Char(compute='_compute_assist_next')
    assist_status = fields.Char(string='Où on en est', compute='_compute_assist_next')

    @api.depends('assist_step', 'state', 'name', 'child_ids.state', 'child_ids.assist_step', 'child_ids.name',
                 'child_ids.assist_sent_date', 'assist_sent_date')
    def _compute_assist_next(self):
        for task in self:
            step = task._assist_get_next()
            task.assist_next_id = step
            kind = step._assist_kind() if step else False
            task.assist_next_step = kind
            # The step is named by its sub-task: that is what the team wrote.
            task.assist_next_label = step.name if step else False
            task.assist_button_label = ASSIST_BUTTONS.get(kind, False)
            task.assist_status = step._assist_get_status() if step else False

    def _assist_get_next(self):
        """The first open sub-task; the task itself when it has none. Only for a case."""
        self.ensure_one()
        if not self.case_id or self.is_template or self.state in CLOSED_STATES:
            return self.browse()
        if self.parent_id or not self.child_ids:
            return self if self.state not in CLOSED_STATES else self.browse()
        return self.child_ids.filtered(lambda t: t.state not in CLOSED_STATES).sorted('sequence')[:1]

    def _assist_kind(self):
        """The step of this task: its own, or what its operation calls for."""
        self.ensure_one()
        if self.assist_step:
            return self.assist_step
        if not self.parent_id and self.booking_event_type:
            return 'book_operation'
        return 'manual'

    # Where the work is

    def _assist_event_type(self):
        self.ensure_one()
        return self.assist_event_type or self.booking_event_type or self.parent_id.booking_event_type

    def _assist_operations(self):
        """The operations of the case that this step is about, not cancelled."""
        self.ensure_one()
        event_type = self._assist_event_type()
        task = self.parent_id or self
        operations = self.case_id.operation_ids.filtered(lambda b: b.state != 'cancelled')
        linked = operations.filtered(lambda b: b.task_id == task)
        if linked and (not event_type or linked.filtered(lambda b: b.event_type == event_type)):
            return linked.filtered(lambda b: not event_type or b.event_type == event_type)
        return operations.filtered(lambda b: b.event_type == event_type) if event_type else operations.browse()

    def _assist_form(self):
        self.ensure_one()
        return self.case_id.form_ids.filtered(lambda f: f.type_id == self.assist_form_type_id)[:1]

    def _assist_get_status(self):
        self.ensure_one()
        kind = self._assist_kind()
        if kind == 'declaration_fill' and self.assist_sent_date:
            return self.env._("Envoyée le %s : en attente de la famille.",
                              format_datetime(self.env, self.assist_sent_date, dt_format='d MMM, HH:mm'))
        if kind == 'services_summary' and not self._assist_summary_operations():
            return self.env._("Ajoutez d'abord les services (exposition, cérémonie...) dans l'onglet Services du dossier.")
        if kind == 'declaration_validate' and self.case_id.death_declaration_ids[:1].state == 'submitted':
            return self.env._("La famille a soumis la déclaration : à vérifier.")
        if kind == 'declaration_transmit' and self._assist_death_declaration_form():
            return self.env._("Le formulaire est au dossier : marquez-le transmis une fois envoyé.")
        if kind == 'staff_operation':
            operations = self._assist_operations()
            if not operations:
                return self.env._("L'opération n'est pas encore réservée.")
            missing = sum(operations.mapped('open_shift_count'))
            if missing:
                return self.env._("%s poste(s) à combler.", missing)
        if kind == 'form' and (form := self._assist_form()):
            states = dict(form._fields['state']._description_selection(self.env))
            return self.env._("Le formulaire est au dossier : %s.", states.get(form.state, '').lower())
        if kind == 'obituary_approval' and self.case_id.obituary_approval_state == 'requested':
            return self.env._("Demandée : en attente de la famille.")
        if kind == 'obituary_approval' and self.case_id.obituary_approval_state == 'changes':
            return self.env._("La famille demande des changements : %s", self.case_id.obituary_approval_note or '')
        if kind not in AUTO_STEPS:
            return self.env._("Quand c'est fait, cliquez « Marquer fait ».")
        return False

    # Buttons

    def action_assist_run(self):
        """Do the next step of this task (or this step, on a sub-task), or open where to do it."""
        self.ensure_one()
        step = self.assist_next_id
        if not step:
            raise UserError(self.env._("Il n'y a plus d'étape à faire dans cette tâche."))
        method = getattr(step, '_assist_run_%s' % step._assist_kind(), None)
        if not method:
            raise UserError(self.env._("Cette étape se fait hors du logiciel : cliquez « Marquer fait » une fois faite."))
        return method()

    def action_assist_mark_done(self):
        """The next step was done another way: tick it, and close the task if it was the last."""
        self.ensure_one()
        step = self.assist_next_id
        if not step:
            return False
        step.state = '1_done'
        step.message_post(body=self.env._("Marquée faite par %s.", self.env.user.name))
        self._assist_close_parents(step)
        return True

    def action_assist_fill_here(self):
        """Fill in the declaration with the family, at the funeral home."""
        self.ensure_one()
        return self.case_id.action_open_death_declaration()

    def _assist_family_manager(self):
        """The relative who manages the family space: the payer by default."""
        self.ensure_one()
        # Same right as the invitation from the case: inviting creates accounts.
        if not self.env.user.has_group('base.group_partner_manager'):
            raise AccessError(self.env._("Seuls les gestionnaires de contacts peuvent inviter au portail."))
        case = self.case_id
        members = case.family_member_ids
        manager = members.filtered(lambda m: m.portal_role == 'manager')[:1]
        if manager:
            return manager
        payer = case.responsible_partner_id
        if not payer:
            raise UserError(self.env._(
                "Indiquez d'abord le répondant du dossier : c'est lui qui recevra l'accès."))
        member = members.filtered(lambda m: m.partner_id == payer)[:1]
        if member:
            member.portal_role = 'manager'
        else:
            # Not named in the obituary: the advisor sets the real relation later if needed.
            member = members.create({
                'case_id': case.id, 'partner_id': payer.id, 'portal_role': 'manager',
                'relation': 'other', 'relation_other': self.env._("Répondant"), 'in_obituary': False,
            })
        return member

    def _assist_notify(self, message):
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {'type': 'success', 'message': message, 'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}},
        }

    def _assist_open(self, record, view_xmlid=None, name=None):
        action = {
            'type': 'ir.actions.act_window',
            'res_model': record._name,
            'res_id': record.id,
            'views': [(self.env.ref(view_xmlid).id if view_xmlid else False, 'form')],
            'target': 'current',
        }
        if name:
            action['name'] = name
        return action

    # Family

    def _assist_run_declaration_fill(self):
        member = self._assist_family_manager()
        declaration = self.case_id.death_declaration_ids[:1]
        if declaration and declaration.state != 'draft':
            self._assist_refresh_cases(self.case_id)
            raise UserError(self.env._("La famille a déjà soumis la déclaration."))
        if not declaration:
            # Started from what the case knows, so that the family only completes it.
            self.case_id.action_open_death_declaration()
        message = self.env._(
            "Pour la déclaration de décès, nous avons besoin de quelques renseignements sur %s. "
            "Le bouton ci-dessous vous mène directement au questionnaire : vous pouvez le remplir "
            "en plusieurs fois, et nous le vérifions avant de le transmettre au Directeur de l'état civil.",
            self.case_id.deceased_name)
        member._send_portal_invitation(welcome_message=message, subpath='/declaration')
        self.assist_sent_date = fields.Datetime.now()
        self.message_post(body=self.env._("Déclaration envoyée à %s.", member.display_name))
        return self._assist_notify(self.env._("Déclaration envoyée à %s.", member.display_name))

    def _assist_run_declaration_validate(self):
        return self.case_id.action_open_death_declaration()

    def _assist_death_declaration_form(self):
        form_type = self.env.ref('funeral_forms.form_type_death_declaration', raise_if_not_found=False)
        return self.case_id.form_ids.filtered(lambda f: f.type_id == form_type)[:1]

    def _assist_run_declaration_transmit(self):
        form = self._assist_death_declaration_form()
        if not form:
            form_type = self.env.ref('funeral_forms.form_type_death_declaration')
            form = self.env['ofunero.form'].create({'case_id': self.case_id.id, 'type_id': form_type.id})
        return self._assist_open(form)

    def _assist_run_family_access(self):
        member = self._assist_family_manager()
        member._send_portal_invitation()
        self._assist_refresh_cases(self.case_id)
        return self._assist_notify(self.env._("Invitation envoyée à %s.", member.display_name))

    def _assist_run_meeting_schedule(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Fixer la rencontre avec la famille"),
            'res_model': 'ofunero.assist.meeting.wizard',
            'views': [(False, 'form')],
            'target': 'new',
            'context': {'default_case_id': self.case_id.id},
        }

    def _assist_summary_operations(self):
        self.ensure_one()
        return self.case_id.operation_ids.filtered(
            lambda b: b.state != 'cancelled' and b.event_type not in SUMMARY_EXCLUDED_EVENTS
        ).sorted('date_start')

    def _assist_run_services_summary(self):
        if not self._assist_summary_operations():
            raise UserError(self.env._(
                "Il n'y a encore aucun service à annoncer : ajoutez l'exposition ou la cérémonie "
                "dans l'onglet Services du dossier."))
        member = self._assist_family_manager()
        if not (member.partner_id.email or member.email):
            raise UserError(self.env._("%s n'a pas de courriel.", member.display_name))
        # Sent as the company, like the other family emails; the family member is the record.
        self.env.ref('funeral_task_assist.mail_template_services_summary').send_mail(member.id)
        self.assist_sent_date = fields.Datetime.now()
        self.message_post(body=self.env._("Récapitulatif des services envoyé à %s.", member.display_name))
        self._assist_refresh_cases(self.case_id)
        return self._assist_notify(self.env._("Récapitulatif envoyé à %s.", member.display_name))

    # Operations

    def _assist_run_book_operation(self):
        operations = self._assist_operations()
        if operations:
            return self._assist_open(operations[:1])
        task = self.parent_id or self
        event_type = self._assist_event_type()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Réserver"),
            'res_model': 'ofunero.room.booking',
            'views': [(False, 'form')],
            'target': 'current',
            'context': {
                'default_case_id': self.case_id.id,
                'default_event_type': event_type,
                'default_task_id': task.id,
                'default_name': task.name,
                'default_user_id': (task.user_ids[:1] or self.env.user).id,
            },
        }

    def _assist_run_staff_operation(self):
        operations = self._assist_operations()
        if not operations:
            return self._assist_run_book_operation()
        return self._assist_open(operations.sorted(lambda b: -b.open_shift_count)[:1])

    def _assist_run_open_operation(self):
        return self._assist_run_book_operation()

    # Forms

    def _assist_run_form(self):
        if not self.assist_form_type_id:
            raise UserError(self.env._("Choisissez le formulaire visé sur le modèle de cette étape."))
        form = self._assist_form() or self.env['ofunero.form'].create({
            'case_id': self.case_id.id, 'type_id': self.assist_form_type_id.id})
        return self._assist_open(form)

    # Obituary

    def _assist_run_obituary_edit(self):
        return self._assist_open(self.case_id, 'funeral_task_assist.ofunero_funeral_case_view_form_obituary',
                                 self.env._("Avis de décès"))

    def _assist_run_obituary_approval(self):
        if not self.case_id.has_obituary:
            return self._assist_run_obituary_edit()
        if not self.case_id._get_family_managers():
            self._assist_family_manager()._send_portal_invitation()
        self.case_id.action_request_obituary_approval()
        return self._assist_notify(self.env._("Avis envoyé à la famille pour approbation."))

    def _assist_run_obituary_publish(self):
        if not self.case_id.has_obituary:
            return self._assist_run_obituary_edit()
        self.case_id.obituary_published = True
        self._assist_refresh_cases(self.case_id)
        return self.case_id.action_open_obituary()

    def _assist_run_obituary_hours(self):
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Heures affichées sur l'avis"),
            'res_model': 'ofunero.room.booking',
            'views': [(self.env.ref('funeral_task_assist.ofunero_room_booking_view_list_obituary').id, 'list')],
            'domain': [('case_id', '=', self.case_id.id), ('state', '!=', 'cancelled')],
            'context': {'default_case_id': self.case_id.id},
            'target': 'current',
        }

    # Elsewhere

    def _assist_run_purchase(self):
        """Open the request for quotation of this item for the case; create it when there is none.

        The item comes from the contract line of the task (a newspaper notice, a
        stone...): it is a service that makes a task, so nothing in Odoo buys it.
        """
        if not self.env['purchase.order'].has_access('create'):
            raise UserError(self.env._("Il faut les droits d'achat pour commander : demandez-le à la direction."))
        case = self.case_id
        # sudo: only to read which item the contract sold (product, quantity, contract
        # number); a buyer may not have sales rights. The purchase itself is not sudo.
        sale_line = (self.sale_line_id or self.parent_id.sale_line_id).sudo()
        product = sale_line.product_id
        if not product:
            # A task added by hand: nothing says what to buy.
            return self._assist_new_purchase_order(case)
        orders = self.env['purchase.order'].search([
            ('case_id', '=', case.id), ('state', '!=', 'cancel'), ('order_line.product_id', '=', product.id)])
        if len(orders) == 1:
            return self._assist_open(orders)
        if orders:
            action = case.action_view_purchase_orders()
            action['domain'] = [('id', 'in', orders.ids)]
            return action
        seller = product._select_seller(quantity=sale_line.product_uom_qty, uom_id=sale_line.product_uom_id)
        line_vals = {'product_id': product.id, 'product_qty': sale_line.product_uom_qty or 1.0}
        if 'sale_line_id' in self.env['purchase.order.line']._fields:
            line_vals['sale_line_id'] = sale_line.id
        if not seller:
            # No usual supplier on the product: the team picks the newspaper.
            return self._assist_new_purchase_order(case, sale_line, line_vals)
        order = self.env['purchase.order'].create({
            'partner_id': seller['partner_id'].id,
            'case_id': case.id,
            'origin': sale_line.order_id.name,
            'order_line': [Command.create(line_vals)],
        })
        self.message_post(body=self.env._("Demande de prix %s créée.", order._get_html_link()))
        return self._assist_open(order)

    def _assist_new_purchase_order(self, case, sale_line=None, line_vals=None):
        context = {'default_case_id': case.id}
        if sale_line:
            context['default_origin'] = sale_line.order_id.name
        if line_vals:
            context['default_order_line'] = [Command.create(line_vals)]
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Demande de prix"),
            'res_model': 'purchase.order',
            'views': [(False, 'form')],
            'target': 'current',
            'context': context,
        }

    # When a step is done

    def _assist_is_done(self):
        self.ensure_one()
        case = self.case_id
        declaration = case.death_declaration_ids[:1]
        kind = self._assist_kind()
        if kind == 'declaration_fill':
            return declaration.state in ('submitted', 'validated')
        if kind == 'declaration_validate':
            return declaration.state == 'validated'
        if kind == 'declaration_transmit':
            return self._assist_death_declaration_form().state == 'done'
        if kind == 'meeting_schedule':
            return bool(case.meeting_date)
        if kind == 'services_summary':
            return bool(self.assist_sent_date)
        if kind == 'family_access':
            return any(m.portal_role == 'manager' and m.invitation_date for m in case.family_member_ids)
        if kind == 'book_operation':
            # A main task with an operation stays open until the operation is over (auto_close).
            return bool(self.parent_id) and bool(self._assist_operations())
        if kind == 'staff_operation':
            operations = self._assist_operations()
            return bool(operations) and not any(operations.mapped('open_shift_count'))
        if kind == 'form':
            return self._assist_form().state in ('ready', 'done')
        if kind == 'obituary_edit':
            return bool(case.has_obituary)
        if kind == 'obituary_approval':
            return case.obituary_approval_state == 'approved'
        if kind == 'obituary_publish':
            return bool(case.obituary_published)
        if kind == 'obituary_hours':
            return any(self._assist_operations().mapped('show_on_obituary'))
        return False

    @api.model
    def _assist_close_parents(self, steps):
        parents = steps.parent_id.filtered(
            lambda p: p.state not in CLOSED_STATES and all(c.state in CLOSED_STATES for c in p.child_ids))
        if parents:
            parents.sudo().write({'state': '1_done'})
            for parent in parents:
                parent.sudo().message_post(body=self.env._("Toutes les étapes sont faites : tâche fermée."))

    @api.model
    def _assist_refresh_cases(self, cases):
        """Tick the steps that are done; close a task once all its sub-tasks are.

        sudo: the event (a family submission, a form handed over) can come from a user who
        cannot write tasks.
        """
        if not cases:
            return
        steps = self.sudo().search([
            ('case_id', 'in', cases.ids), '|', ('parent_id', '!=', False), ('assist_step', '!=', False),
            ('state', 'not in', CLOSED_STATES), ('is_template', '=', False),
        ])
        done = steps.filtered(lambda t: t._assist_kind() in AUTO_STEPS and t._assist_is_done())
        if not done:
            return
        done.write({'state': '1_done'})
        self._assist_close_parents(done)

    @api.model
    def _cron_assist_refresh(self):
        cases = self.sudo().search([
            ('parent_id', '!=', False), ('state', 'not in', CLOSED_STATES),
            ('is_template', '=', False), ('case_id', '!=', False),
        ]).case_id
        self._assist_refresh_cases(cases)
