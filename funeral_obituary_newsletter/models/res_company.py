import logging
from datetime import datetime

import pytz
from babel.dates import format_date

from odoo import api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

DEFAULT_TZ = 'America/Toronto'


class ResCompany(models.Model):
    _inherit = 'res.company'

    obituary_newsletter_active = fields.Boolean(
        string='Envoyer les avis de décès chaque jour',
        help="Chaque jour, à l'heure choisie, les avis publiés depuis la dernière infolettre "
             "partent à la liste d'envoi. Aucun envoi s'il n'y a aucun nouvel avis.")
    obituary_newsletter_list_id = fields.Many2one(
        'mailing.list', string="Liste d'envoi des avis", ondelete='set null')
    obituary_newsletter_hour = fields.Float(
        string="Heure d'envoi", default=18.0,
        help="Heure locale du salon (fuseau de la société), arrondie à l'heure qui suit.")
    obituary_newsletter_last_date = fields.Date(
        string='Dernière infolettre des avis', readonly=True, copy=False)

    @api.constrains('obituary_newsletter_hour')
    def _check_obituary_newsletter_hour(self):
        for company in self:
            if not 0 <= company.obituary_newsletter_hour < 24:
                raise ValidationError(self.env._("L'heure d'envoi doit être entre 0 h et 23 h 59."))

    # ------------------------------------------------------------------
    # Daily send
    # ------------------------------------------------------------------

    def _get_obituary_tz(self):
        self.ensure_one()
        try:
            return pytz.timezone(self.partner_id.tz or DEFAULT_TZ)
        except pytz.UnknownTimeZoneError:
            return pytz.timezone(DEFAULT_TZ)

    @api.model
    def _cron_send_obituary_newsletter(self):
        """Hourly: each salon sends once a day, at its own hour."""
        companies = self.search([
            ('obituary_newsletter_active', '=', True),
            ('obituary_newsletter_list_id', '!=', False),
        ])
        for company in companies:
            now = datetime.now(company._get_obituary_tz())
            if now.hour + now.minute / 60 < company.obituary_newsletter_hour:
                continue
            if company.obituary_newsletter_last_date == now.date():
                continue
            company._send_obituary_newsletter(now.date())

    def _get_obituary_newsletter_cases(self):
        """Published obituaries, public on the website, not announced yet."""
        self.ensure_one()
        return self.env['ofunero.funeral.case'].search([
            ('company_id', '=', self.id),
            ('obituary_published', '=', True),
            ('obituary_published_date', '!=', False),
            ('obituary_mailing_id', '=', False),
            ('death_date', '!=', False),
        ], order='obituary_published_date, id')

    def _send_obituary_newsletter(self, day):
        """Create and send the newsletter of the day; nothing without a new obituary.

        :return: the mailing, or an empty recordset
        """
        self.ensure_one()
        self.obituary_newsletter_last_date = day
        cases = self._get_obituary_newsletter_cases()
        if not cases:
            return self.env['mailing.mailing']
        mailing = self._create_obituary_newsletter(cases, day)
        mailing.action_launch()
        cases.obituary_mailing_id = mailing
        _logger.info("Obituary newsletter %s: %d obituaries for company %s", mailing.id, len(cases), self.id)
        return mailing

    def _create_obituary_newsletter(self, cases, day):
        self.ensure_one()
        body = self._render_obituary_newsletter(cases, day)
        vals = {
            'subject': self.env._("Avis de décès du %s", self._format_obituary_date(day)),
            'preview': ', '.join(case.partner_id._get_obituary_name() for case in cases)[:200],
            'mailing_model_id': self.env['ir.model']._get_id('mailing.list'),
            'contact_list_ids': [fields.Command.set(self.obituary_newsletter_list_id.ids)],
            'body_arch': body,
            'body_html': body,
        }
        if self.email:
            vals['email_from'] = self.email_formatted
        return self.env['mailing.mailing'].create(vals)

    @staticmethod
    def _format_obituary_date(day):
        text = format_date(day, format='d MMMM y', locale='fr_CA')
        return '1er' + text[1:] if day.day == 1 else text

    def _get_obituary_newsletter_values(self, cases, day):
        self.ensure_one()
        site = self.website_id or self
        site_url = site.get_base_url().rstrip('/')
        cards = []
        for case in cases:
            partner = case.partner_id
            years = ' – '.join(str(d.year) for d in (partner.birth_date, partner.death_date) if d)
            death_line = self.env._("Décès le %s", self._format_obituary_date(partner.death_date))
            if partner.death_place:
                death_line = self.env._("%(date)s, à %(place)s", date=death_line, place=partner.death_place)
            cards.append({
                'name': partner._get_obituary_name(),
                'heading_label': case.heading_label or self.env._("En souvenir de"),
                'years': years,
                'death_line': death_line,
                'url': site_url + case.get_obituary_url(),
                'photo_url': partner.image_1920 and '%s/avis-de-deces/%d/photo' % (site_url, case.id),
            })
        return {
            'company': self,
            'day_label': self._format_obituary_date(day),
            'cards': cards,
            'single': len(cards) == 1,
            'site_url': site_url,
            'list_url': site_url + '/avis-de-deces',
            # Placeholder replaced by mass_mailing with each recipient's own link;
            # it must be on the base URL of the recipient (a mailing contact).
            'unsubscribe_url': self.env['mailing.contact'].get_base_url().rstrip('/') + '/unsubscribe_from_list',
        }

    def _render_obituary_newsletter(self, cases, day):
        values = self._get_obituary_newsletter_values(cases, day)
        return str(self.env['ir.qweb']._render('funeral_obituary_newsletter.obituary_newsletter_body', values))
