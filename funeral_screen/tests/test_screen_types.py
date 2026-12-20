from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch

import pytz
from psycopg2 import IntegrityError

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, HttpCase, new_test_user, tagged
from odoo.tools import file_path, mute_logger
from odoo.tools.binary import BinaryBytes

from odoo.addons.funeral_album.tests.common import picture
from odoo.addons.funeral_deceased.tests.common import (
    TRACKER_MARKERS,
    create_funeral_case,
    enable_website_trackers,
    staff_groups,
)
from odoo.addons.funeral_screen.controllers import screen as screen_controller

TZ = pytz.timezone('America/Toronto')


@tagged('post_install', '-at_install')
class TestScreenTypes(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.ref('base.default_website').company_id.partner_id.tz = TZ.zone
        # The dev database has its own bookings and images.
        cls.env['ofunero.room.booking'].search([('state', '=', 'confirmed')]).write({'state': 'cancelled'})
        cls.env['ofunero.screen.image'].search([]).write({'active': False})
        cls.case = create_funeral_case(
            cls.env, 'Jeanne Tremblay', birth_date='1942-03-04', obituary_published=True,
            image_1920=BinaryBytes(picture()))
        cls.draft_case = create_funeral_case(cls.env, 'Paul Gagnon', image_1920=BinaryBytes(picture()))
        cls.location, cls.church = cls.env['res.partner'].create([
            {'name': 'Salon des Pins', 'is_funeral_location': True},
            {'name': 'Église du Lac', 'is_funeral_location': True},
        ])
        cls.room, cls.other_room = cls.env['ofunero.room'].create([
            {'name': name, 'location_id': cls.location.id} for name in ('Salle Érable', 'Salle Bouleau')])
        cls.manager = new_test_user(
            cls.env, 'screen_types_manager',
            staff_groups(cls.env, 'base.group_user,funeral_screen.group_screen_manager'))
        cls.employee = new_test_user(cls.env, 'screen_types_employee', 'base.group_user')

    def setUp(self):
        super().setUp()
        # Noon at the funeral home: "today" holds a few hours on both sides.
        noon = TZ.localize(datetime(2026, 12, 15, 12)).astimezone(pytz.utc).replace(tzinfo=None)
        self.now = noon
        patcher = patch.object(fields.Datetime, 'now', lambda *args: self.now)
        self.startPatcher(patcher)

    def _screen(self, screen_type, **values):
        return self.env['ofunero.screen'].create({
            'name': 'Écran', 'state': 'paired', 'screen_type': screen_type, **values})

    def _book(self, start, case=None, hours=2, **values):
        """Book ``hours`` hours from ``start`` hours after noon."""
        values = {'room_id': self.room.id, 'event_type': 'visitation', 'show_on_obituary': True, **values}
        return self.env['ofunero.room.booking'].create({
            'name': 'Objet interne', 'notes': 'Note interne', 'case_id': (case or self.case).id,
            'date_start': self.now + timedelta(hours=start),
            'date_end': self.now + timedelta(hours=start + hours), **values})

    def _state(self, screen, status=200):
        response = self.url_open('/ecran/%s/etat' % screen.token)
        self.assertEqual(response.status_code, status)
        return response.json() if status == 200 else None

    def _names(self, screen):
        return [person['name'] for person in self._state(screen)['people']]

    def _status(self, url):
        return self.url_open(url).status_code

    # Addresses

    def test_each_type_has_its_page(self):
        enable_website_trackers(self.env)
        for screen_type in ('promo', 'upcoming', 'door', 'kiosk'):
            with self.subTest(screen_type=screen_type):
                screen = self._screen(screen_type, room_id=self.room.id)
                self.assertGreaterEqual(len(screen.token), 40)
                self.assertTrue(screen.page_url.endswith('/ecran/' + screen.token))
                page = self.url_open('/ecran/' + screen.token)
                self.assertEqual(page.status_code, 200)
                # The class which starts the script of the page.
                self.assertIn('class="o_funeral_screen o_funeral_screen_%s"' % screen_type, page.text)
                self.assertEqual(page.headers['Referrer-Policy'], 'no-referrer')
                for marker in TRACKER_MARKERS:
                    self.assertNotIn(marker, page.text)
                # The Raspberry Pi looks for this key.
                self.assertIn('session', self._state(screen))

    def test_page_reloads_after_an_update(self):
        self.room._ensure_screen_token()
        module = self.env.ref('base.module_funeral_screen')
        for token in (self.room.screen_token, self._screen('kiosk').token):
            base = '/ecran/' + token
            version = self.url_open(base + '/etat').json()['version']
            self.assertEqual(version, module.latest_version)
            # The same on the page, or it would reload for nothing.
            self.assertIn('data-version="%s"' % version, self.url_open(base).text)

    def test_room_and_free_screens_have_no_page_of_their_own(self):
        screen = self._screen('room', room_id=self.room.id)
        self.assertFalse(screen.token)
        self.assertEqual(screen.page_url, self.room.screen_url)
        free = self._screen('url', url='https://example.com/menu', room_id=self.room.id)
        self.assertEqual(free.page_url, 'https://example.com/menu')
        free.screen_type = 'door'
        self.assertEqual(self._status('/ecran/' + free.token), 200)
        # Back to a free address: the key no longer opens anything.
        free.screen_type = 'url'
        self._state(free, status=404)

    def test_renewed_address(self):
        screen = self._screen('promo')
        token = screen.token
        screen.with_user(self.manager).action_renew_token()
        self.assertNotEqual(screen.token, token)
        self.assertEqual(self._status('/ecran/' + token), 404)
        with self.assertRaises(AccessError):
            screen.with_user(self.employee).action_renew_token()

    def test_screen_without_device(self):
        screen = self._screen('promo')
        self.assertEqual(screen.with_user(self.employee).status, 'manual')
        self.assertFalse(screen.copy().token == screen.token)

    def test_manager_creates_each_type_from_the_form(self):
        Screens = self.env['ofunero.screen'].with_user(self.manager).with_context(default_state='paired')
        for screen_type, values in (
            ('room', {'room_id': self.room}), ('door', {'room_id': self.room}), ('kiosk', {}),
            ('promo', {}), ('upcoming', {'upcoming_days': 3}), ('url', {'url': 'https://example.com/menu'}),
        ):
            with self.subTest(screen_type=screen_type):
                form = Form(Screens)
                form.name = 'Écran'
                form.screen_type = screen_type
                for name, value in values.items():
                    form[name] = value
                screen = form.save()
                self.assertEqual(screen.status, 'manual')
                self.assertEqual(bool(screen.page_url), screen_type != 'room' or bool(self.room.screen_url))
        form = Form(Screens)
        form.name = 'Porte sans salle'
        form.screen_type = 'door'
        with self.assertRaises(AssertionError):
            form.save()
        for model in ('ofunero.screen.image', 'ofunero.screen.welcome'):
            Form(self.env[model].with_user(self.manager))

    def test_migration_keeps_what_the_screens_show(self):
        path = file_path('funeral_screen/migrations/20.0.1.4.0/post-migrate.py')
        spec = spec_from_file_location('screen_types_migration', path)
        script = module_from_spec(spec)
        spec.loader.exec_module(script)
        in_room = self._screen('room', room_id=self.room.id, url='https://example.com/old')
        free = self._screen('room', url='https://example.com/menu')
        empty = self._screen('room')
        self.env.flush_all()
        script.migrate(self.env.cr, '20.0.1.3.0')
        self.env.invalidate_all()
        self.assertEqual((in_room + free + empty).mapped('screen_type'), ['room', 'url', 'room'])

    # Idle screen

    def test_welcome_of_the_funeral_home(self):
        self.room.action_generate_screen_token()
        base = '/ecran/%s' % self.room.screen_token
        company = self.env.ref('base.default_website').company_id
        company.write({'screen_welcome_logo': False, 'screen_welcome_image': False, 'screen_welcome_message': False})
        self.assertEqual(
            self.url_open(base + '/etat').json()['welcome'], {'logo_url': '', 'image_url': '', 'message': ''})
        for kind in ('logo', 'image'):
            self.assertEqual(self._status('%s/accueil/%s' % (base, kind)), 404)

        self.env['ofunero.screen.welcome'].with_user(self.manager).with_company(company).create({
            'screen_welcome_logo': True,
            'screen_welcome_image': BinaryBytes(picture()),
            'screen_welcome_message': 'Bienvenue',
        }).action_save()
        company.logo = BinaryBytes(picture())
        welcome = self.url_open(base + '/etat').json()['welcome']
        self.assertEqual(welcome['message'], 'Bienvenue')
        for key in ('logo_url', 'image_url'):
            response = self.url_open(welcome[key])
            self.assertTrue(response.headers['Content-Type'].startswith('image/'), key)
        self.assertEqual(self._status('/ecran/%s/accueil/image' % ('a' * 43)), 404)

        self.room.screen_show_welcome = False
        self.assertIsNone(self.url_open(base + '/etat').json()['welcome'])

    def test_welcome_is_set_by_managers_only(self):
        with self.assertRaises(AccessError):
            self.env['ofunero.screen.welcome'].with_user(self.employee).create({})
        company = self.env.company
        company.screen_welcome_message = 'Bonjour'
        values = self.env['ofunero.screen.welcome'].with_user(self.manager).default_get(['screen_welcome_message'])
        self.assertEqual(values['screen_welcome_message'], 'Bonjour')

    # Reception

    def _promo(self, name, **values):
        return self.env['ofunero.screen.image'].create({
            'name': name, 'image_1920': BinaryBytes(picture()), **values})

    def test_promo_order_duration_and_dates(self):
        screen, other = self._screen('promo'), self._screen('promo')
        last = self._promo('Dernière', sequence=30)
        first = self._promo('Première', sequence=10, duration=5, date_start='2026-12-15', date_end='2026-12-15')
        hidden = self._promo('Finie', date_end='2026-12-14') + self._promo('Future', date_start='2026-12-16') \
            + self._promo('Ailleurs', screen_ids=other.ids) + self._promo('Archivée', active=False)
        slides = self._state(screen)['slides']
        self.assertEqual([slide['duration'] for slide in slides], [5, 10])
        for slide, image in zip(slides, first + last, strict=True):
            self.assertIn('/promo/%d?' % image.id, slide['url'])
            self.assertTrue(self.url_open(slide['url']).headers['Content-Type'].startswith('image/'))
        for image in hidden:
            self.assertEqual(self._status('/ecran/%s/promo/%d' % (screen.token, image.id)), 404, image.name)
        self.assertEqual(len(self._state(other)['slides']), 3)

    def test_promo_screen_without_image_says_so(self):
        self.env.user.tz = TZ.zone
        screen, other = self._screen('room', room_id=self.room.id), self._screen('promo')
        image = self._promo('Ailleurs', screen_ids=other.ids)
        # The form tells it as soon as the type is chosen.
        with Form(screen) as form:
            form.screen_type = 'promo'
            self.assertEqual(form.promo_image_count, 0)
        self.assertFalse(self._state(screen)['slides'])
        self.assertEqual(other.promo_image_count, 1)
        image.screen_ids = False
        screen.invalidate_recordset(['promo_image_count'])
        self.assertEqual(screen.promo_image_count, 1)
        self.assertEqual(len(self._state(screen)['slides']), 1)

    def test_promo_day_is_the_one_of_the_funeral_home(self):
        screen = self._screen('promo')
        self._promo('Aujourd’hui', date_end='2026-12-15')
        # 11 pm at the funeral home, already the next day in UTC.
        self.now += timedelta(hours=11)
        self.assertEqual(len(self._state(screen)['slides']), 1)
        self.now += timedelta(hours=2)
        self.assertFalse(self._state(screen)['slides'])

    def test_promo_limits(self):
        with self.assertRaises(ValidationError):
            self._promo('À l’envers', date_start='2026-12-15', date_end='2026-12-14')
        with self.assertRaises(AccessError):
            self.env['ofunero.screen.image'].with_user(self.employee).create({'name': 'x', 'image_1920': False})
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self._promo('Éclair', duration=0)

    # Services to come

    def test_upcoming_shows_every_event(self):
        screen = self._screen('upcoming')
        self._book(1)
        self._book(27, event_type='funeral', room_id=False, location_id=self.church.id)
        # Neither announced nor published: shown all the same (choice of Kevin).
        self._book(5, case=self.draft_case, show_on_obituary=False, event_type='reception')
        state = self._state(screen)
        self.assertEqual([person['name'] for person in state['people']], ['Jeanne Tremblay', 'Paul Gagnon'])
        self.assertEqual(state['today'], 'Mardi 15 décembre')
        person = state['people'][0]
        self.assertEqual(person['years'], '1942 - 2026')
        self.assertEqual(person['events'], [
            {'label': 'Exposition', 'day': "Aujourd'hui", 'hours': '13 h à 15 h', 'place': 'Salle Érable'},
            {'label': 'Cérémonie', 'day': 'Demain', 'hours': '15 h à 17 h', 'place': 'Église du Lac'},
        ])
        self.assertEqual(self._status(person['portrait_url']), 200)
        alive = self.env['ofunero.funeral.case'].create({'first_name': 'Marcel', 'last_name': 'Vivant'})
        self._book(8, case=alive)
        self.assertEqual(self._status('/ecran/%s/portrait/%d' % (screen.token, alive.id)), 404)
        text = self.url_open('/ecran/%s/etat' % screen.token).text
        for secret in ('Objet interne', 'Note interne', 'Vivant'):
            self.assertNotIn(secret, text)

    def test_upcoming_period_and_location(self):
        screen = self._screen('upcoming', upcoming_days=2)
        ended = self._book(-4)
        self.assertFalse(self._names(screen))
        ended.state = 'cancelled'
        later = self._book(48)
        self.assertFalse(self._names(screen))
        screen.upcoming_days = 3
        self.assertTrue(self._names(screen))
        screen.location_id = self.church
        self.assertFalse(self._names(screen))
        screen.location_id = self.location
        self.assertTrue(self._names(screen))
        later.state = 'cancelled'
        self.assertFalse(self._names(screen))
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            screen.upcoming_days = 0
            screen.flush_recordset()

    # Promotional images of a free room

    def test_free_room_shows_the_promo_images(self):
        self.room._ensure_screen_token()
        inside, door = self._screen('room', room_id=self.room.id), self._screen('door', room_id=self.room.id)
        image, elsewhere = self._promo('Partout', duration=5), self._promo('Accueil', screen_ids=self._screen('promo').ids)
        bases = ['/ecran/' + self.room.screen_token, '/ecran/' + door.token]

        def slides():
            return [self.url_open(base + '/etat').json().get('idle_slides') for base in bases]

        for base, (slide,) in zip(bases, slides(), strict=True):
            self.assertEqual(slide['duration'], 5)
            self.assertEqual(self._status(slide['url']), 200)
            self.assertEqual(self._status('%s/promo/%d' % (base, elsewhere.id)), 404)
        # One screen of the room only.
        image.screen_ids = door
        self.assertEqual([len(found) for found in slides()], [0, 1])
        image.screen_ids = inside
        self.assertEqual([len(found) for found in slides()], [1, 0])
        image.screen_ids = False

        # From 30 minutes before a booking, even when it shows nothing.
        booking = self._book(0.4)
        for values in ({}, {'show_album_on_screen': False}, {'event_type': 'preparation'}):
            booking.write(values)
            self.assertFalse(any(slides()), values)
            for base in bases:
                self.assertEqual(self._status('%s/promo/%d' % (base, image.id)), 404)
        booking.state = 'cancelled'
        self.assertTrue(all(slides()))

        with Form(inside.with_user(self.manager)) as form:
            form.room_show_promo = False
        self.assertFalse(self.room.screen_show_promo)
        self.assertFalse(any(slides()))

    def test_lists_have_no_promo_images(self):
        image = self._promo('Partout')
        for screen in self._screen('upcoming') + self._screen('kiosk', room_id=self.room.id):
            self.assertFalse(self._state(screen).get('idle_slides'))
            self.assertEqual(self._status('/ecran/%s/promo/%d' % (screen.token, image.id)), 404)

    # Door of a room

    def test_door_names_the_deceased_of_the_room(self):
        screen = self._screen('door', room_id=self.room.id)
        self.assertIsNone(self._state(screen)['session'])
        self.assertIsNotNone(self._state(screen)['welcome'])
        booking = self._book(-1, case=self.draft_case)
        self._book(-1, room_id=self.other_room.id)
        session = self._state(screen)['session']
        self.assertEqual(session['name'], 'Paul Gagnon')
        self.assertEqual(session['event']['hours'], '11 h à 13 h')
        self.assertEqual(self._status(session['portrait_url']), 200)
        self.assertEqual(self._status('/ecran/%s/portrait/%d' % (screen.token, self.case.id)), 404)
        # Only the album is left out of the room, not the name on the door.
        booking.show_album_on_screen = False
        self.assertTrue(self._state(screen)['session'])

    def test_transfers_and_preparations_on_request(self):
        door = self._screen('door', room_id=self.room.id)
        lists = self._screen('upcoming') + self._screen('kiosk')
        booking = self._book(-1, event_type=False)
        self.assertTrue(self._state(door)['session'])
        for event_type in ('preparation', 'transfer'):
            booking.event_type = event_type
            (door + lists).show_operations = False
            self.assertIsNone(self._state(door)['session'], event_type)
            for screen in lists:
                self.assertFalse(self._names(screen), event_type)
            (door + lists).show_operations = True
            self.assertTrue(self._state(door)['session'], event_type)
            for screen in lists:
                self.assertTrue(self._names(screen), event_type)

    # Touch screen

    def _send(self, screen, case=None, **values):
        response = self.url_open('/ecran/%s/message' % screen.token, json={
            'case_id': (case or self.case).id, 'author_name': 'Luc Roy', 'message': 'Sincères condoléances.', **values})
        return response.json()

    def _messages(self):
        return self.env['ofunero.condolence'].search([('case_id', 'in', (self.case + self.draft_case).ids)])

    def test_kiosk_offers_the_events_of_the_day(self):
        screen = self._screen('kiosk')
        self._book(-5)
        self._book(3, case=self.draft_case, event_type='burial', room_id=False, show_on_obituary=False)
        # Published or not, ended or to come, but only today.
        self.assertEqual(self._names(screen), ['Jeanne Tremblay', 'Paul Gagnon'])
        self.now += timedelta(days=1)
        self.assertFalse(self._names(screen))

    def test_kiosk_of_one_room(self):
        screen = self._screen('kiosk', room_id=self.other_room.id)
        self._book(0)
        self.assertFalse(self._names(screen))
        self.assertEqual(self._send(screen)['error'], 'closed')
        self._book(0, case=self.draft_case, room_id=self.other_room.id)
        self.assertEqual(self._names(screen), ['Paul Gagnon'])

    def test_kiosk_message_waits_for_moderation(self):
        screen = self._screen('kiosk')
        self._book(0, case=self.draft_case)
        answer = self._send(
            screen, self.draft_case, is_private=True, state='published', author_id=self.env.user.partner_id.id)
        self.assertEqual(answer, {'sent': True, 'error': ''})
        message = self._messages()
        self.assertRecordValues(message, [{
            'case_id': self.draft_case.id, 'author_name': 'Luc Roy', 'author_email': False,
            'message': 'Sincères condoléances.', 'state': 'draft', 'visibility': 'family', 'author_id': False,
        }])
        self.assertTrue(self._send(screen, self.draft_case, author_email='Luc@Example.com')['sent'])
        self.assertIn('luc@example.com', self._messages().mapped('author_email'))

    def test_kiosk_refuses(self):
        screen = self._screen('kiosk')
        self.assertEqual(self._send(screen)['error'], 'closed')
        self._book(0)
        for values in (
            {'author_name': ' '}, {'message': ''}, {'message': ['x']}, {'message': 'x' * 5001},
            {'author_email': 'luc'},
        ):
            self.assertEqual(self._send(screen, **values)['error'], 'invalid', values)
        self.assertEqual(self._send(screen, case_id='1')['error'], 'closed')
        url = '/ecran/%s/message' % screen.token
        self.assertEqual(self.url_open(url, data='{').status_code, 400)
        self.assertEqual(self.url_open(url, json=['x']).status_code, 400)
        self.assertFalse(self._messages())
        self.patch(screen_controller, 'MAX_PENDING_PER_CASE', 1)
        self.assertTrue(self._send(screen)['sent'])
        self.assertEqual(self._send(screen)['error'], 'busy')

    def test_only_a_kiosk_takes_messages(self):
        self._book(0)
        for screen_type in ('door', 'upcoming', 'promo'):
            screen = self._screen(screen_type, room_id=self.room.id)
            response = self.url_open('/ecran/%s/message' % screen.token, json={'case_id': self.case.id})
            self.assertEqual(response.status_code, 404, screen_type)
