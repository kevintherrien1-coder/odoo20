"""A relative's request to join the family space, sent from a public page.

The address of that page is shown as a QR code on the screen of a room
(funeral_screen). The family manager accepts or refuses it in the family
space; an employee may do the same from the case.
"""

from markupsafe import escape

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import email_normalize

from odoo.addons.funeral_family.models.ofunero_family_member import OBITUARY_RELATIONS

from .ofunero_family_member import EMAIL_MAX_LENGTH, NAME_FORBIDDEN_PARTS, NAME_MAX_LENGTH

# A stranger with the address cannot fill the family's list.
MAX_PENDING_REQUESTS = 20
REQUEST_MESSAGE_MAX_LENGTH = 500
ELIDED_INITIALS = 'aàâeéèêëiîïoôuùûyh'


def french_of(name):
    """Return "de Jeanne" or "d'Alcide"."""
    return ("d'%s" if name[:1].lower() in ELIDED_INITIALS else 'de %s') % name


class OfuneroFamilyAccessRequest(models.Model):
    _name = 'ofunero.family.access.request'
    _description = "Demande d'accès à l'espace famille"
    _order = 'create_date desc, id desc'
    _rec_name = 'full_name'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', required=True, readonly=True,
        ondelete='cascade', index=True)
    first_name = fields.Char(string='Prénom', required=True, readonly=True)
    last_name = fields.Char(string='Nom de famille', required=True, readonly=True)
    full_name = fields.Char(string='Nom', compute='_compute_full_name')
    # "de Jeanne Tremblay" or "d'Alcide Raymond", for the email to the family.
    of_deceased = fields.Char(string='Du défunt', compute='_compute_of_deceased')
    email = fields.Char(string='Courriel', required=True, readonly=True)
    relation = fields.Selection(selection=OBITUARY_RELATIONS, string='Lien', required=True, readonly=True)
    message = fields.Text(string='Message', readonly=True)
    state = fields.Selection(
        selection=[
            ('pending', 'En attente'),
            ('accepted', 'Acceptée'),
            ('refused', 'Refusée'),
        ],
        string='État', default='pending', required=True, readonly=True, index=True)
    decided_by_id = fields.Many2one(
        'res.partner', string='Décidée par', readonly=True, ondelete='set null')
    decision_date = fields.Datetime(string='Décidée le', readonly=True)
    member_id = fields.Many2one(
        'ofunero.family.member', string='Proche invité', readonly=True, ondelete='set null')

    @api.depends('first_name', 'last_name')
    def _compute_full_name(self):
        for access in self:
            access.full_name = ' '.join(filter(None, [access.first_name, access.last_name]))

    @api.depends('case_id.deceased_name')
    def _compute_of_deceased(self):
        for access in self:
            access.of_deceased = french_of(access.case_id.deceased_name or '')

    # Public page

    def _parse_public_request(self, post):
        """Return the checked values of the public form, or raise UserError."""
        values = {}
        for name in ('first_name', 'last_name'):
            value = ' '.join((post.get(name) or '').split())
            if not value:
                raise UserError(self.env._("Indiquez votre prénom et votre nom."))
            if len(value) > NAME_MAX_LENGTH or any(part in value.lower() for part in NAME_FORBIDDEN_PARTS):
                raise UserError(self.env._("Le prénom ou le nom contient des caractères non permis."))
            values[name] = value
        email = email_normalize((post.get('email') or '').strip())
        if not email or len(email) > EMAIL_MAX_LENGTH:
            raise UserError(self.env._("Indiquez une adresse courriel, par exemple nom@exemple.com."))
        relation = post.get('relation')
        if relation not in dict(OBITUARY_RELATIONS):
            raise UserError(self.env._("Choisissez votre lien avec la personne."))
        message = (post.get('message') or '').strip()
        if len(message) > REQUEST_MESSAGE_MAX_LENGTH:
            raise UserError(self.env._("Le message est trop long."))
        return {**values, 'email': email, 'relation': relation, 'message': message or False}

    def _create_public_request(self, case, post):
        """Create the request of a visitor of the public page, then tell the
        family manager. ``self`` and ``case`` are sudo-ed.

        Return False, without creating anything, when the email already has a
        request waiting or an access to this family space: the visitor is told
        the same as for a new request, so nothing about the family is revealed.
        """
        values = self._parse_public_request(post)
        pending = self.search([('case_id', '=', case.id), ('state', '=', 'pending')])
        if any(access.email == values['email'] for access in pending):
            return False
        family = case.family_member_ids.filtered(lambda member: member.portal_role != 'none')
        if any(email_normalize(member.partner_id.email or member.email) == values['email'] for member in family):
            return False
        if len(pending) >= MAX_PENDING_REQUESTS:
            raise UserError(self.env._(
                "La famille a déjà beaucoup de demandes à lire. Communiquez avec le salon."))
        access = self.create({**values, 'case_id': case.id})
        access._notify_family()
        return access

    def _notify_family(self):
        """Email the family managers, or ask the funeral home when there is none."""
        self.ensure_one()
        managers = self.case_id._get_family_managers()
        if not managers:
            self.case_id.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=self.env._("Portail famille : demande d'accès"),
                note=escape(self.env._(
                    "%(name)s (%(email)s) demande à ajouter des photos. Aucun responsable de la "
                    "famille n'a accès à l'espace famille : acceptez ou refusez dans le dossier.",
                    name=self.full_name, email=self.email)),
                user_id=self.case_id._get_alert_user().id,
            )
            return
        # Sent as the superuser, like the invitations: the visitor has no right
        # on the family, and the managers' emails are never shown to them.
        template = self.env.ref('funeral_portal.mail_template_family_access_request').with_user(SUPERUSER_ID)
        for manager in managers:
            template.send_mail(self.id, email_values={
                'recipient_ids': [(4, manager.partner_id.id)],
            })

    # Decision

    def _check_pending(self):
        self.ensure_one()
        if self.state != 'pending':
            raise UserError(self.env._("Cette demande a déjà reçu une réponse."))

    def _get_invite_values(self):
        """The answers of the invitation of a relative, from this request."""
        return {
            'first_name': self.first_name,
            'last_name': self.last_name,
            'email': self.email,
            'relation': self.relation,
            'portal_role': 'contributor',
        }

    def _set_decision(self, state, partner, member=None):
        # sudo: the family manager has no right on the requests; the request
        # is one of their deceased, checked by the caller.
        self.sudo().write({
            'state': state,
            'decided_by_id': partner.id,
            'decision_date': fields.Datetime.now(),
            'member_id': member.id if member else False,
        })

    def action_accept(self):
        """Accept the request from the case: add the relative as a contributor and invite them."""
        self.ensure_one()
        # Same right as the invitation from the case: inviting creates accounts.
        if not self.env.user.has_group('base.group_partner_manager'):
            raise AccessError(self.env._("Seuls les gestionnaires de contacts peuvent inviter au portail."))
        self._check_pending()
        family = self.case_id.family_member_ids
        if any(email_normalize(member.partner_id.email or member.email) == self.email for member in family):
            raise UserError(self.env._(
                "Un proche du dossier a déjà ce courriel : donnez-lui plutôt un accès dans la liste "
                "des proches, puis refusez cette demande."))
        member = self.env['ofunero.family.member'].create({
            **self._get_invite_values(),
            'case_id': self.case_id.id,
            'in_obituary': False,
        })
        member._send_portal_invitation()
        self._set_decision('accepted', self.env.user.partner_id, member)
        self.case_id.message_post(body=self.env._(
            "Demande d'accès de %s acceptée : invitation envoyée.", self.full_name))
        return True

    def action_refuse(self):
        self.ensure_one()
        self._check_pending()
        self._set_decision('refused', self.env.user.partner_id)
        self.case_id.message_post(body=self.env._("Demande d'accès de %s refusée.", self.full_name))
        return True
