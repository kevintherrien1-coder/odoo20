from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_datetime

CLOSED_STATES = ('1_done', '1_canceled')

ASSIST_STEPS = [
    ('declaration_fill', 'Faire remplir la déclaration de décès par la famille'),
    ('declaration_validate', 'Vérifier et valider la déclaration de décès'),
    ('declaration_transmit', "Transmettre la déclaration au Directeur de l'état civil"),
    ('family_access', "Donner accès à l'espace famille"),
    ('meeting_schedule', 'Fixer la rencontre avec la famille'),
    ('services_summary', 'Envoyer le récapitulatif des services à la famille'),
]
# What the button of each step says.
ASSIST_BUTTONS = {
    'declaration_fill': "Envoyer la déclaration à la famille",
    'declaration_validate': "Vérifier et valider",
    'declaration_transmit': "Préparer pour l'état civil",
    'family_access': "Inviter le responsable de la famille",
    'meeting_schedule': "Fixer la rencontre",
    'services_summary': "Envoyer le récapitulatif",
}
# Operations shown to the family in the summary: not the work behind the scenes.
SUMMARY_EXCLUDED_EVENTS = ('transfer', 'preparation')


class ProjectTask(models.Model):
    _inherit = 'project.task'

    assist_step = fields.Selection(
        ASSIST_STEPS, string='Étape assistée',
        help="Sur une sous-tâche d'un modèle : la tâche montre un bouton qui fait cette étape, "
             "et la sous-tâche se coche toute seule quand c'est fait.")
    assist_sent_date = fields.Datetime(string='Envoyée à la famille le', copy=False, readonly=True)
    assist_next_id = fields.Many2one(
        'project.task', string='Prochaine étape', compute='_compute_assist_next')
    assist_next_label = fields.Char(string='Prochaine étape', compute='_compute_assist_next')
    assist_next_step = fields.Selection(ASSIST_STEPS, compute='_compute_assist_next')
    assist_button_label = fields.Char(compute='_compute_assist_next')
    assist_status = fields.Char(string='Où on en est', compute='_compute_assist_next')

    @api.depends('assist_step', 'state', 'child_ids.state', 'child_ids.assist_step', 'child_ids.assist_sent_date',
                 'assist_sent_date')
    def _compute_assist_next(self):
        labels = dict(ASSIST_STEPS)
        for task in self:
            if task.assist_step and task.state not in CLOSED_STATES:
                step = task
            else:
                step = task.child_ids.filtered(
                    lambda t: t.assist_step and t.state not in CLOSED_STATES).sorted('sequence')[:1]
            task.assist_next_id = step
            task.assist_next_step = step.assist_step
            task.assist_next_label = step and labels[step.assist_step]
            task.assist_button_label = step and ASSIST_BUTTONS[step.assist_step]
            task.assist_status = step and step._assist_get_status()

    # The work of each step

    def _assist_get_status(self):
        self.ensure_one()
        if self.assist_step == 'declaration_fill' and self.assist_sent_date:
            return self.env._("Envoyée le %s : en attente de la famille.",
                              format_datetime(self.env, self.assist_sent_date, dt_format='d MMM, HH:mm'))
        if self.assist_step == 'services_summary' and not self._assist_summary_operations():
            return self.env._("Ajoutez d'abord les services (exposition, cérémonie...) dans l'onglet Services du dossier.")
        if self.assist_step == 'declaration_validate':
            declaration = self.case_id.death_declaration_ids[:1]
            if declaration.state == 'submitted':
                return self.env._("La famille a soumis la déclaration : à vérifier.")
        if self.assist_step == 'declaration_transmit' and self._assist_death_declaration_form():
            return self.env._("Le formulaire est au dossier : marquez-le transmis une fois envoyé.")
        return False

    def action_assist_run(self):
        """Do the next step of this task (or this step, on a sub-task)."""
        self.ensure_one()
        step = self.assist_next_id
        if not step:
            raise UserError(self.env._("Il n'y a plus d'étape à faire dans cette tâche."))
        if not step.case_id:
            raise UserError(self.env._("Cette tâche n'est liée à aucun dossier."))
        return getattr(step, '_assist_run_%s' % step.assist_step)()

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
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ofunero.form',
            'res_id': form.id,
            'views': [(False, 'form')],
            'target': 'current',
        }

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

    # When a step is done

    def _assist_is_done(self):
        self.ensure_one()
        case = self.case_id
        declaration = case.death_declaration_ids[:1]
        if self.assist_step == 'declaration_fill':
            return declaration.state in ('submitted', 'validated')
        if self.assist_step == 'declaration_validate':
            return declaration.state == 'validated'
        if self.assist_step == 'declaration_transmit':
            return self._assist_death_declaration_form().state == 'done'
        if self.assist_step == 'meeting_schedule':
            return bool(case.meeting_date)
        if self.assist_step == 'services_summary':
            return bool(self.assist_sent_date)
        if self.assist_step == 'family_access':
            return any(m.portal_role == 'manager' and m.invitation_date for m in case.family_member_ids)
        return False

    @api.model
    def _assist_refresh_cases(self, cases):
        """Tick the assisted steps that are done; close a task once all its sub-tasks are.

        sudo: the event (a family submission, a form handed over) can come from a user who
        cannot write tasks.
        """
        if not cases:
            return
        Task = self.sudo()
        steps = Task.search([
            ('case_id', 'in', cases.ids), ('assist_step', '!=', False),
            ('state', 'not in', CLOSED_STATES), ('is_template', '=', False),
        ])
        done = steps.filtered(lambda t: t._assist_is_done())
        if not done:
            return
        done.write({'state': '1_done'})
        parents = done.parent_id.filtered(
            lambda p: p.state not in CLOSED_STATES and all(c.state in CLOSED_STATES for c in p.child_ids))
        if parents:
            parents.write({'state': '1_done'})
            for parent in parents:
                parent.message_post(body=self.env._("Toutes les étapes sont faites : tâche fermée."))

    @api.model
    def _cron_assist_refresh(self):
        cases = self.sudo().search([
            ('assist_step', '!=', False), ('state', 'not in', CLOSED_STATES),
            ('is_template', '=', False), ('case_id', '!=', False),
        ]).case_id
        self._assist_refresh_cases(cases)
