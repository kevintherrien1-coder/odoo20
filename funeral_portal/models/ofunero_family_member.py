from datetime import timedelta

from markupsafe import escape

from odoo import SUPERUSER_ID, Command, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools import email_normalize, html_sanitize

# Roles the family manager may give: naming a manager stays with the funeral home.
MANAGER_ROLES = ('contributor', 'reader', 'photos', 'none')
# Limits of what a family manager can send from the portal.
MAX_FAMILY_MEMBERS = 50
INVITATION_DELAY = timedelta(minutes=10)
NAME_MAX_LENGTH = 64
EMAIL_MAX_LENGTH = 254
# A name typed on the portal is emailed by the funeral home: no link in it.
NAME_FORBIDDEN_PARTS = ('/', ':', '@', '<', '>', 'www.')


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    portal_account_state = fields.Selection(
        selection=[
            ('none', 'Pas invité'),
            ('invited', 'Invité, jamais connecté'),
            ('active', 'Accès utilisé'),
        ],
        string='Compte',
        compute='_compute_portal_account',
    )
    portal_login_date = fields.Datetime(string='Dernière connexion', compute='_compute_portal_account')

    @api.depends('partner_id', 'invitation_date')
    def _compute_portal_account(self):
        for member in self:
            # sudo: only the date of the last sign-in of the relative's account is read.
            user = member.partner_id.sudo().with_context(active_test=False).user_ids[:1]
            member.portal_login_date = user.login_date
            if user.login_date:
                member.portal_account_state = 'active'
            elif member.invitation_date:
                member.portal_account_state = 'invited'
            else:
                member.portal_account_state = 'none'

    def action_send_invitation(self):
        """Invite this relative, or send their invitation again, from the case."""
        self.ensure_one()
        # Same right as the invitation wizard: inviting creates accounts.
        if not self.env.user.has_group('base.group_partner_manager'):
            raise AccessError(self.env._("Seuls les gestionnaires de contacts peuvent inviter au portail."))
        if self._was_invited_recently():
            raise UserError(self.env._("Une invitation vient d'être envoyée. Réessayez dans quelques minutes."))
        self._send_portal_invitation()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': self.env._("Invitation envoyée à %s.", self.display_name),
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    # Access

    @api.model
    def _get_portal_domain(self, partner):
        """Return the domain of the family spaces open to ``partner``."""
        return Domain([
            ('partner_id', '=', partner.id),
            ('portal_role', '!=', 'none'),
            ('partner_id.is_deceased', '=', False),
            ('partner_id.death_date', '=', False),
        ])

    @api.model
    def _get_portal_member(self, user, case_id):
        """Return the membership opening the family space of ``case_id`` to
        ``user``, or an empty recordset. The result is sudo-ed.
        """
        # sudo: portal users have no access right on the funeral models; this
        # search, limited to their own contact, is the access check itself.
        return self.sudo().search(
            self._get_portal_domain(user.partner_id) & Domain('case_id', '=', case_id),
            limit=1,
        )

    @api.model
    def _get_staff_preview_member(self, user, case_id):
        """Return an unsaved reader membership letting an employee see the
        family space of ``case_id`` as the family does, or an empty recordset.

        Read only: it never reaches a POST route, and its reader role opens no
        management page. Only for those who may read the case and the family's
        papers (the death declaration): the family space shows them.
        """
        if not user._is_internal():
            return self.browse()
        case = self.env['ofunero.funeral.case'].with_user(user).browse(case_id).exists()
        if not (case and case.has_access('read')
                and self.env['ofunero.death.declaration'].with_user(user).has_access('read')):
            return self.browse()
        # sudo: the record is never saved; the checks above are the access.
        return self.sudo().new({
            'case_id': case.id,
            'partner_id': user.partner_id.id,
            'relation': 'other',
            'portal_role': 'reader',
            'in_obituary': False,
        })

    # Invitation

    @api.model
    def _get_default_welcome_message(self, deceased):
        if not deceased.is_deceased:
            # End of life: the person is alive.
            return self.env._(
                "Nous sommes là pour vous accompagner.\n\n"
                "Cet espace privé vous permet de préparer avec nous les arrangements pour %s.",
                deceased.deceased_name,
            )
        return self.env._(
            "Nous vous offrons nos plus sincères condoléances.\n\n"
            "Cet espace privé réunit les renseignements sur les rassemblements et les "
            "messages de sympathie reçus en mémoire de %s.",
            deceased.deceased_name,
        )

    def _is_email_taken(self, email):
        """Tell whether an account already uses ``email``, as login or address.

        A second account with the same address would make signing in and
        resetting a password ambiguous.
        """
        # sudo: only the existence of such an account is read.
        return bool(self.env['res.users'].sudo().with_context(active_test=False).search_count(
            Domain('login', '=', email) | Domain('email_normalized', '=', email), limit=1))

    def _get_existing_account(self, email):
        """Return the one account an employee's invitation may reuse for ``email``.

        Only an employee links a relative to an account that already exists:
        a family manager could otherwise reach the account of anyone whose
        email they know.
        """
        if not self.env.user._is_internal():
            return self.env['res.users']
        # sudo: an employee inviting a relative finds the account using their email.
        users = self.env['res.users'].sudo().with_context(active_test=False).search(
            Domain('login', '=', email) | Domain('email_normalized', '=', email), limit=2)
        return users if len(users) == 1 else self.env['res.users']

    def _get_invitation_error(self):
        """Return why this relative cannot be invited, or False."""
        self.ensure_one()
        member = self.sudo()
        partner = member.partner_id
        name = member.display_name
        if self.portal_role == 'none':
            return self.env._("Choisissez d'abord un rôle dans le portail pour %s.", name)
        if member.is_predeceased or partner.is_deceased:
            return self.env._("%s est une personne décédée.", name)
        email = email_normalize(partner.email or member.email)
        if not email:
            return self.env._("%s n'a pas de courriel valide.", name)
        users = partner.with_context(active_test=False).user_ids
        if users and not users.filtered('active'):
            return self.env._("Le compte de %s est désactivé.", partner.name)
        if not users and self._is_email_taken(email):
            existing = self._get_existing_account(email)
            if not existing:
                return self.env._("Le courriel de %s est déjà utilisé par un autre compte.", name)
            if not existing.active:
                return self.env._("Le compte de %s est désactivé.", name)
            if existing.partner_id == member.case_id.partner_id:
                return self.env._("La personne du dossier ne peut pas être son propre proche.")
            if existing.partner_id in (member.case_id.family_member_ids - member).partner_id:
                return self.env._("%s est déjà dans la famille de ce dossier.", existing.partner_id.name)
        return False

    def _ensure_contact(self):
        """Give a contact with an account to a relative who gets access to the portal.

        A relative only named in the obituary has none. When an employee
        invites an email that already has an account, the line is linked to
        that account. An employee's line is also linked to the one existing
        contact with that email, so the contact is not created twice; the
        family, from the portal, never gets an existing contact.
        """
        is_employee = self.env.user._is_internal()
        for member in self.sudo():
            if member.partner_id.user_ids:
                continue
            email = email_normalize(member.partner_id.email or member.email)
            existing = email and self._is_email_taken(email) and self._get_existing_account(email)
            if existing:
                member.partner_id = existing.partner_id
                continue
            if member.partner_id:
                continue
            contact = is_employee and email and member._get_existing_contact(email)
            if contact:
                member.partner_id = contact
                continue
            # sudo: creating the contact of a relative being invited; only the
            # names and email of the line are written.
            member.partner_id = self.env['res.partner'].create({
                'first_name': member.first_name,
                'last_name': member.last_name,
                'email': email_normalize(member.email),
                'phone': member.phone,
            })

    def _get_existing_contact(self, email):
        """Return the only contact who could be this relative, found by email."""
        self.ensure_one()
        contacts = self.env['res.partner'].search([
            ('email_normalized', '=', email),
            ('is_company', '=', False),
            ('id', 'not in', (self.case_id.partner_id | self.case_id.family_member_ids.partner_id).ids),
        ], limit=2)
        return contacts if len(contacts) == 1 and not contacts.is_deceased else self.env['res.partner']

    def _create_portal_user(self):
        self.ensure_one()
        partner = self.sudo().partner_id
        company = partner.company_id or self.env.company
        email = email_normalize(partner.email)
        # sudo: creating the account of an invited relative; every value comes
        # from the contact checked by _get_invitation_error.
        Users = self.env['res.users'].sudo().with_company(company).with_context(no_reset_password=True)
        user = Users._create_user_from_template({
            'email': email,
            'login': email,
            'partner_id': partner.id,
            'company_id': company.id,
            'company_ids': [Command.set(company.ids)],
        })
        user.write({'group_ids': [
            Command.link(self.env.ref('base.group_portal').id),
            Command.unlink(self.env.ref('base.group_public').id),
        ]})
        return user

    def _check_invitation_template(self, template):
        """Return ``template``, or the standard invitation, once checked."""
        default = self.env.ref('funeral_portal.mail_template_family_invitation')
        template = template or default
        if template != default and not (
                template.is_family_invitation and template.model == self._name):
            raise UserError(self.env._(
                "Le modèle « %s » n'est pas une invitation à l'espace famille.", template.name))
        return template

    def _render_invitation_message(self, template=None, welcome_message=None):
        """Render the editable part of an invitation: (subject, body).

        The greeting, the access button and the signature are not in it:
        _render_invitation_layout adds them for each relative.
        """
        self.ensure_one()
        template = self._check_invitation_template(template).with_context(
            welcome_message=welcome_message or self._get_default_welcome_message(self.sudo().case_id))
        return (
            template._render_field('subject', self.ids)[self.id],
            template._render_field('body_html', self.ids)[self.id],
        )

    def _render_invitation_layout(self, body, invitation_url, is_activation):
        """Wrap the message in what each relative gets: greeting and access button."""
        self.ensure_one()
        return self.env['ir.qweb']._render('funeral_portal.family_invitation_layout', {
            'name': self.sudo().partner_id.name,
            'body': body,
            'invitation_url': invitation_url,
            'is_activation': is_activation,
            'company_name': self.env.company.name,
        })

    def _send_portal_invitation(self, welcome_message=None, subpath='', template=None, subject=None, body=None):
        """Create the missing accounts and email each relative their access.

        ``subpath`` leads to a page of the family space (``/declaration``).
        ``template`` is an invitation template (``is_family_invitation``),
        the standard invitation by default. ``subject`` and ``body`` replace
        what it would render (text corrected in « Inviter la famille ») : the
        body is sanitized and never rendered as a template.
        Callers must have checked that the current user may invite them.
        """
        template = self._check_invitation_template(template)
        if body is not None:
            body = html_sanitize(body, sanitize_style=True)
        for member in self:
            if error := member._get_invitation_error():
                raise UserError(error)
            member._ensure_contact()
            # sudo: reading the account and preparing the signup token of the
            # relative being invited.
            partner = member.sudo().partner_id
            user = partner.user_ids[:1] or member._create_portal_user()
            path = '/my/defunt/%d%s' % (member.case_id.id, subpath)
            # An account already used keeps its password: no signup token.
            is_activation = not (user.login_date or user._is_internal())
            if is_activation:
                partner.signup_prepare()
                url = partner._get_signup_url_for_action(url=path)[partner.id]
            else:
                url = partner.get_base_url() + path
            # Sent as the superuser: a message can be read by whoever created
            # it, and this one holds the relative's signup link, which neither
            # the family manager nor an employee must get.
            sender = template.with_user(SUPERUSER_ID).with_company(self.env.company)
            member_subject, member_body = member.with_env(sender.env)._render_invitation_message(
                sender, welcome_message)
            email_values = {
                'subject': subject or member_subject,
                'body_html': member._render_invitation_layout(
                    member_body if body is None else body, url, is_activation),
            }
            sender.send_mail(member.id, email_values=email_values)
            member.sudo().invitation_date = fields.Datetime.now()

    # Family manager, from the portal. ``self`` is the manager's own membership,
    # as returned by _get_portal_member.

    def _check_manager(self):
        self.ensure_one()
        if self.portal_role != 'manager':
            raise UserError(self.env._("Seul le responsable de la famille peut gérer les accès."))

    def _check_managed(self, member):
        """Check that the manager may change the access of ``member``."""
        self._check_manager()
        if member.case_id != self.case_id or member == self or member.portal_role == 'manager':
            raise UserError(self.env._("Cet accès est géré par le salon."))

    def _log_family_change(self, body):
        """Keep a trace of what the manager did on the deceased's contact."""
        self.case_id._message_log(body=escape(body), author_id=self.partner_id.id)

    def _manager_set_condolence_hidden(self, condolence, hidden):
        """Hide a message of sympathy from the public obituary, or show it again.

        The family still reads it in its space.
        """
        self._check_manager()
        if (condolence.case_id != self.case_id or condolence.state != 'published'
                or condolence.visibility == 'family'):
            raise UserError(self.env._("Ce message n'est pas sur l'avis de décès."))
        if bool(hidden) == condolence.obituary_hidden:
            return
        # sudo: a portal user cannot write ofunero.condolence; the message is
        # one of the manager's deceased (checked above) and only its
        # visibility on the obituary changes.
        if hidden:
            condolence.sudo().action_hide_from_obituary()
            body = self.env._(
                "Portail famille : %(manager)s a masqué de l'avis le message de %(author)s.",
                manager=self.partner_id.name, author=condolence.author_name)
        else:
            condolence.sudo().action_show_on_obituary()
            body = self.env._(
                "Portail famille : %(manager)s a réaffiché sur l'avis le message de %(author)s.",
                manager=self.partner_id.name, author=condolence.author_name)
        self._log_family_change(body)

    def _ask_funeral_home(self, summary, note):
        self.case_id.activity_schedule(
            'mail.mail_activity_data_todo',
            summary=summary,
            note=escape(note),
            user_id=self.case_id._get_alert_user().id,
        )

    def _manager_invite_relative(self, post):
        """Add a relative who gets an access, and invite them.

        Return False when the email cannot be used: the funeral home is then
        asked to follow up. Existing contacts are never searched nor linked.
        """
        self._check_manager()
        first_name = self._parse_family_text('first_name', post.get('first_name'))
        last_name = self._parse_family_text('last_name', post.get('last_name'))
        if not first_name or not last_name:
            raise UserError(self.env._("Indiquez le prénom et le nom."))
        email = email_normalize((post.get('email') or '').strip())
        if not email or len(email) > EMAIL_MAX_LENGTH:
            raise UserError(self.env._("Indiquez un courriel valide."))
        relation = post.get('relation')
        if relation not in dict(self._fields['relation'].selection):
            raise UserError(self.env._("Choisissez le lien avec le défunt."))
        portal_role = post.get('portal_role')
        if portal_role not in MANAGER_ROLES or portal_role == 'none':
            raise UserError(self.env._("Choisissez un rôle."))
        family = self.case_id.family_member_ids.filtered('partner_id')
        if len(family) >= MAX_FAMILY_MEMBERS:
            raise UserError(self.env._("La liste des accès est complète. Communiquez avec le salon."))
        if any(email_normalize(member.partner_id.email) == email for member in family):
            raise UserError(self.env._("Un proche de la liste a déjà ce courriel."))
        if self._is_email_taken(email):
            self._ask_funeral_home(
                self.env._("Portail famille : invitation à compléter"),
                self.env._(
                    "%(manager)s veut inviter %(first_name)s %(last_name)s (%(email)s), mais ce "
                    "courriel a déjà un compte.",
                    manager=self.partner_id.name, first_name=first_name, last_name=last_name, email=email,
                ),
            )
            return False
        # sudo: portal users cannot create contacts; only these checked values
        # are written, on a new contact.
        partner = self.env['res.partner'].sudo().create({
            'first_name': first_name,
            'last_name': last_name,
            'email': email,
        })
        member = self.create({
            'case_id': self.case_id.id,
            'partner_id': partner.id,
            'relation': relation,
            'portal_role': portal_role,
            # Given an access, not named in the obituary unless the family adds them.
            'in_obituary': False,
        })
        member._send_portal_invitation()
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a invité %(relative)s.",
            manager=self.partner_id.name, relative=partner.name,
        ))
        return member

    def _get_managed_access_request(self, request_id):
        """Return the pending request ``request_id`` of the manager's deceased (sudo-ed)."""
        self._check_manager()
        # sudo: the family manager has no right on the requests; only those of
        # their own deceased are searched.
        access = self.env['ofunero.family.access.request'].sudo().search([
            ('id', '=', request_id), ('case_id', '=', self.case_id.id),
        ])
        if not access:
            raise UserError(self.env._("Cette demande n'existe plus."))
        access._check_pending()
        return access

    def _manager_accept_access_request(self, request_id):
        """Invite the relative who asked, as a contributor.

        Return the new relative, or False when their email already has an
        account: the request is accepted and the funeral home follows up, as
        for any invitation from the family space.
        """
        access = self._get_managed_access_request(request_id)
        member = self._manager_invite_relative(access._get_invite_values())
        access._set_decision('accepted', self.partner_id, member or None)
        if not member:
            self._log_family_change(self.env._(
                "Portail famille : %(manager)s a accepté la demande d'accès de %(relative)s ; "
                "le salon doit compléter l'invitation.",
                manager=self.partner_id.name, relative=access.full_name,
            ))
        return member

    def _manager_refuse_access_request(self, request_id):
        access = self._get_managed_access_request(request_id)
        access._set_decision('refused', self.partner_id)
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a refusé la demande d'accès de %(relative)s.",
            manager=self.partner_id.name, relative=access.full_name,
        ))

    def _manager_set_role(self, member, portal_role):
        """Change the role of a relative, inviting those who gain access."""
        self._check_managed(member)
        if portal_role not in MANAGER_ROLES:
            raise UserError(self.env._("Choisissez un rôle."))
        if portal_role == member.portal_role:
            return
        gains_access = member.portal_role == 'none'
        member.portal_role = portal_role
        if gains_access:
            if error := member._get_invitation_error():
                raise UserError(error)
            if not member._was_invited_recently():
                member._send_portal_invitation()
        role_labels = dict(self._fields['portal_role'].selection)
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a donné le rôle « %(role)s » à %(relative)s.",
            manager=self.partner_id.name, role=role_labels[portal_role], relative=member.display_name,
        ))

    def _manager_resend_invitation(self, member):
        self._check_managed(member)
        if member._was_invited_recently():
            raise UserError(self.env._("Une invitation vient d'être envoyée. Réessayez dans quelques minutes."))
        member._send_portal_invitation()

    def _was_invited_recently(self):
        self.ensure_one()
        return bool(self.invitation_date and fields.Datetime.now() - self.invitation_date < INVITATION_DELAY)
