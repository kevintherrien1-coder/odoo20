from datetime import date

from freezegun import freeze_time

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestObituaryNewsletter(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.partner_id.tz = 'America/Toronto'
        cls.mailing_list = cls.env['mailing.list'].create({
            'name': 'Avis de décès [TEST]',
            'contact_ids': [(0, 0, {'name': 'Abonné test', 'email': 'abonne@example.com'})],
        })
        cls.company.write({
            'obituary_newsletter_active': True,
            'obituary_newsletter_list_id': cls.mailing_list.id,
            'obituary_newsletter_hour': 18.0,
            'obituary_newsletter_last_date': False,
        })
        cls.today = date(2026, 12, 12)
        # Obituaries already waiting in the database go out first, out of the tests' way.
        cls.company._send_obituary_newsletter(date(2026, 12, 11))

    def _case(self, first_name, published=True, death_date='2026-12-10', **vals):
        return self.env['ofunero.funeral.case'].create({
            'first_name': first_name,
            'last_name': 'Tremblay',
            'birth_date': '1938-05-01',
            'death_date': death_date,
            'obituary_published': published,
            **vals,
        })

    def test_publication_date_kept(self):
        case = self._case('Jeanne', published=False)
        self.assertFalse(case.obituary_published_date)
        case.obituary_published = True
        first = case.obituary_published_date
        self.assertTrue(first)
        case.obituary_published = False
        case.obituary_published = True
        self.assertEqual(case.obituary_published_date, first)

    def test_newsletter_of_the_day(self):
        jeanne = self._case('Jeanne', death_place='Sherbrooke')
        paul = self._case('Paul', usual_name='Ti-Paul')
        draft = self._case('Brouillon', published=False)
        alive = self._case('Préarrangement', death_date=False)
        mails_before = self.env['mail.mail'].search_count([])

        mailing = self.company._send_obituary_newsletter(self.today)

        self.assertEqual(mailing.state, 'in_queue')
        self.assertEqual(mailing.subject, 'Avis de décès du 12 décembre 2026')
        self.assertEqual(mailing.contact_list_ids, self.mailing_list)
        self.assertEqual((jeanne | paul).obituary_mailing_id, mailing)
        self.assertFalse((draft | alive).obituary_mailing_id)
        body = mailing.body_html
        self.assertIn('Paul (Ti-Paul) Tremblay', body)
        self.assertIn('1938 – 2026', body)
        self.assertIn('Décès le 10 décembre 2026, à Sherbrooke', body)
        self.assertIn(jeanne.get_obituary_url(), body)
        self.assertIn('/unsubscribe_from_list', body)
        self.assertNotIn('Brouillon', body)
        self.assertEqual(self.company.obituary_newsletter_last_date, self.today)
        # Queued for the mass mailing cron only: nothing is sent here.
        self.assertEqual(self.env['mail.mail'].search_count([]), mails_before)

        # An obituary goes out once.
        self.assertFalse(self.company._send_obituary_newsletter(date(2026, 12, 13)))

    def test_nothing_new_nothing_sent(self):
        count = self.env['mailing.mailing'].search_count([])
        self.assertFalse(self.company._send_obituary_newsletter(self.today))
        self.assertEqual(self.env['mailing.mailing'].search_count([]), count)
        self.assertEqual(self.company.obituary_newsletter_last_date, self.today)

    def test_cron_at_the_salon_hour(self):
        case = self._case('Jeanne')
        Company = self.env['res.company']
        with freeze_time('2026-12-12 20:00:00'):  # 15 h in Montréal
            Company._cron_send_obituary_newsletter()
        self.assertFalse(case.obituary_mailing_id)
        with freeze_time('2026-12-12 23:30:00'):  # 18 h 30
            Company._cron_send_obituary_newsletter()
        mailing = case.obituary_mailing_id
        self.assertTrue(mailing)
        # Published after the send: waits for the next day.
        late = self._case('Paul')
        with freeze_time('2026-12-13 00:30:00'):  # 19 h 30, same day
            Company._cron_send_obituary_newsletter()
        self.assertFalse(late.obituary_mailing_id)
        with freeze_time('2026-12-13 23:05:00'):  # next day, 18 h 05
            Company._cron_send_obituary_newsletter()
        self.assertTrue(late.obituary_mailing_id)
        self.assertNotEqual(late.obituary_mailing_id, mailing)

    def test_inactive_salon(self):
        self.company.obituary_newsletter_active = False
        case = self._case('Jeanne')
        with freeze_time('2026-12-12 23:30:00'):
            self.env['res.company']._cron_send_obituary_newsletter()
        self.assertFalse(case.obituary_mailing_id)

    def test_first_of_the_month(self):
        self.assertEqual(self.env['res.company']._format_obituary_date(date(2027, 1, 1)), '1er janvier 2027')
