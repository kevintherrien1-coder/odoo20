"""The summary email of a family space.

It only counts what is new and links to the space: no name, message or photo
travels by email.
"""

from odoo import SUPERUSER_ID, api, fields, models
from odoo.fields import Domain


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    digest_enabled = fields.Boolean(
        string='Courriel récapitulatif',
        default=True,
        help="Reçoit un courriel quand il y a du nouveau dans l'espace famille.",
    )
    digest_date = fields.Datetime(string='Dernier récapitulatif', readonly=True, copy=False)

    def _get_digest_news(self, since):
        """Return one sentence per kind of novelty this relative may see since
        ``since``. Other modules add theirs.
        """
        self.ensure_one()
        news = []
        messages = self.env['ofunero.condolence'].search_count([
            ('deceased_id', '=', self.deceased_id.id),
            ('state', '=', 'published'),
            ('family_published_date', '>', since),
        ])
        if messages:
            news.append(self.env._("Nouveaux messages de sympathie : %s", messages))
        gatherings = self.env['ofunero.room.booking'].search_count([
            ('deceased_id', '=', self.deceased_id.id),
            ('show_on_obituary', '=', True),
            ('state', '=', 'confirmed'),
            ('date_start', '>=', fields.Datetime.now()),
            ('create_date', '>', since),
        ])
        if gatherings:
            news.append(self.env._("Nouveaux rassemblements : %s", gatherings))
        return news

    @api.model
    def _cron_send_family_digests(self):
        """Email each relative having an account what is new since the last
        summary, or since their invitation.
        """
        members = self.search(Domain([
            ('digest_enabled', '=', True),
            ('portal_role', '!=', 'none'),
            ('partner_id.is_deceased', '=', False),
            ('partner_id.death_date', '=', False),
            ('partner_id.email', '!=', False),
            ('partner_id.user_ids.active', '=', True),
            ('deceased_id.is_deceased', '=', True),
        ]))
        template = self.env.ref('funeral_portal.mail_template_family_digest')
        now = fields.Datetime.now()
        for member in members:
            since = member.digest_date or member.invitation_date or member.create_date
            news = member._get_digest_news(since)
            if not news:
                continue
            template.with_user(SUPERUSER_ID).with_context(
                digest_news=news,
                family_url='%s/my/defunt/%d' % (member.partner_id.get_base_url(), member.deceased_id.id),
            ).send_mail(member.id)
            member.digest_date = now
