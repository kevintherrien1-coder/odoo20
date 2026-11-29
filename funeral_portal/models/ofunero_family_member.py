from datetime import timedelta

from markupsafe import escape

from odoo import SUPERUSER_ID, Command, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools import email_normalize

# Roles the family manager may give: naming a manager stays with the funeral home.
MANAGER_ROLES = ('contributor', 'reader', 'none')
# Limits of what a family manager can send from the portal.
MAX_FAMILY_MEMBERS = 50
INVITATION_DELAY = timedelta(minutes=10)
NAME_MAX_LENGTH = 64
EMAIL_MAX_LENGTH = 254
# A name typed on the portal is emailed by the funeral home: no link in it.
NAME_FORBIDDEN_PARTS = ('/', ':', '@', '<', '>', 'www.')


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    # Access

    @api.model
    def _get_portal_domain(self, partner):
        """Return the domain of the family spaces open to ``partner``."""
        return Domain([
            ('partner_id', '=', partner.id),
            ('portal_role', '!=', 'none'),
            ('partner_id.is_deceased', '=', False),
            ('partner_id.death_date', '=', False),
            ('deceased_id.is_deceased', '=', True),
        ])

    @api.model
    def _get_portal_member(self, user, deceased_id):
        """Return the membership opening the family space of ``deceased_id`` to
        ``user``, or an empty recordset. The result is sudo-ed.
        """
        # sudo: portal users have no access right on the funeral models; this
        # search, limited to their own contact, is the access check itself.
        return self.sudo().search(
            self._get_portal_domain(user.partner_id) & Domain('deceased_id', '=', deceased_id),
            limit=1,
        )

    # Invitation

    @api.model
    def _get_default_welcome_message(self, deceased):
        return self.env._(
            "Nous vous offrons nos plus sincères condoléances.\n\n"
            "Cet espace privé réunit les renseignements sur les rassemblements et les "
            "messages de sympathie reçus en mémoire de %s.",
            deceased.name,
        )

    def _is_email_taken(self, email):
        """Tell whether an account already uses ``email``, as login or address.

        A second account with the same address would make signing in and
        resetting a password ambiguous.
        """
        # sudo: only the existence of such an account is read.
        return bool(self.env['res.users'].sudo().with_context(active_test=False).search_count(
            Domain('login', '=', email) | Domain('email_normalized', '=', email), limit=1))

    def _get_invitation_error(self):
        """Return why this relative cannot be invited, or False."""
        self.ensure_one()
        partner = self.sudo().partner_id
        if self.portal_role == 'none':
            return self.env._("Choisissez d'abord un rôle dans le portail pour %s.", partner.name)
        if partner.is_deceased or partner.death_date:
            return self.env._("%s est une personne décédée.", partner.name)
        email = email_normalize(partner.email)
        if not email:
            return self.env._("%s n'a pas de courriel valide.", partner.name)
        users = partner.with_context(active_test=False).user_ids
        if users and not users.filtered('active'):
            return self.env._("Le compte de %s est désactivé.", partner.name)
        if not users and self._is_email_taken(email):
            return self.env._("Le courriel de %s est déjà utilisé par un autre compte.", partner.name)
        return False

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

    def _send_portal_invitation(self, welcome_message=None):
        """Create the missing accounts and email each relative their access.

        Callers must have checked that the current user may invite them.
        """
        template = self.env.ref('funeral_portal.mail_template_family_invitation')
        for member in self:
            if error := member._get_invitation_error():
                raise UserError(error)
            # sudo: reading the account and preparing the signup token of the
            # relative being invited.
            partner = member.sudo().partner_id
            user = partner.user_ids[:1] or member._create_portal_user()
            path = '/my/defunt/%d' % member.deceased_id.id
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
            template.with_user(SUPERUSER_ID).with_company(self.env.company).with_context(
                invitation_url=url,
                is_activation=is_activation,
                welcome_message=welcome_message
                or self._get_default_welcome_message(member.sudo().deceased_id),
            ).send_mail(member.id)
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
        if member.deceased_id != self.deceased_id or member == self or member.portal_role == 'manager':
            raise UserError(self.env._("Cet accès est géré par le salon."))

    def _log_family_change(self, body):
        """Keep a trace of what the manager did on the deceased's contact."""
        self.deceased_id._message_log(body=escape(body), author_id=self.partner_id.id)

    def _ask_funeral_home(self, summary, note):
        self.deceased_id.activity_schedule(
            'mail.mail_activity_data_todo',
            summary=summary,
            note=escape(note),
            user_id=(self.deceased_id.user_id or self.env.ref('base.user_admin')).id,
        )

    def _manager_invite_relative(self, first_name, last_name, email, relation, portal_role):
        """Add a new relative and invite them.

        Return False when the email cannot be used: the funeral home is then
        asked to follow up. Existing contacts are never searched nor linked.
        """
        self._check_manager()
        first_name = (first_name or '').strip()
        last_name = (last_name or '').strip()
        email = email_normalize((email or '').strip())
        if not (0 < len(first_name) <= NAME_MAX_LENGTH and 0 < len(last_name) <= NAME_MAX_LENGTH):
            raise UserError(self.env._("Indiquez le prénom et le nom."))
        full_name = ('%s %s' % (first_name, last_name)).lower()
        if any(part in full_name for part in NAME_FORBIDDEN_PARTS):
            raise UserError(self.env._("Le prénom ou le nom contient des caractères non permis."))
        if not email or len(email) > EMAIL_MAX_LENGTH:
            raise UserError(self.env._("Indiquez un courriel valide."))
        if relation not in dict(self._fields['relation'].selection):
            raise UserError(self.env._("Choisissez le lien avec le défunt."))
        if portal_role not in MANAGER_ROLES or portal_role == 'none':
            raise UserError(self.env._("Choisissez un rôle."))
        family = self.deceased_id.family_member_ids
        if len(family) >= MAX_FAMILY_MEMBERS:
            raise UserError(self.env._("La liste des proches est complète. Communiquez avec le salon."))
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
            'deceased_id': self.deceased_id.id,
            'partner_id': partner.id,
            'relation': relation,
            'portal_role': portal_role,
        })
        member._send_portal_invitation()
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a invité %(relative)s.",
            manager=self.partner_id.name, relative=partner.name,
        ))
        return member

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
            manager=self.partner_id.name, role=role_labels[portal_role], relative=member.partner_id.name,
        ))

    def _manager_resend_invitation(self, member):
        self._check_managed(member)
        if member._was_invited_recently():
            raise UserError(self.env._("Une invitation vient d'être envoyée. Réessayez dans quelques minutes."))
        member._send_portal_invitation()

    def _was_invited_recently(self):
        self.ensure_one()
        return bool(self.invitation_date and fields.Datetime.now() - self.invitation_date < INVITATION_DELAY)
