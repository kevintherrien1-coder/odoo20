from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestTransportPlaces(TransactionCase):

    def test_funeral_place_is_queued_for_geolocation(self):
        hospital = self.env['res.partner'].create({
            'name': 'Hôpital test', 'is_funeral_location': True, 'funeral_location_type': 'hospital',
            'street': '1 rue Test', 'city': 'Magog'})
        self.assertTrue(hospital.should_be_geolocalized)

    def test_family_contact_address_is_not_sent(self):
        contact = self.env['res.partner'].create({'name': 'Proche test', 'street': '2 rue Test', 'city': 'Magog'})
        self.assertFalse(contact.should_be_geolocalized)

    def test_directions_url(self):
        place = self.env['res.partner'].create({
            'name': 'Église test', 'is_funeral_location': True, 'funeral_location_type': 'church',
            'partner_latitude': 45.27, 'partner_longitude': -72.15})
        booking = self.env['ofunero.room.booking'].create({
            'name': 'Transfert', 'event_type': 'transfer', 'location_id': place.id,
            'date_start': '2026-12-10 14:00:00'})
        self.assertEqual(booking.directions_url,
                         'https://www.google.com/maps/dir/?api=1&destination=45.27%2C-72.15')
        place.write({'partner_latitude': 0, 'partner_longitude': 0, 'street': '3 rue Test', 'city': 'Magog'})
        self.assertIn('destination=3+rue+Test%2C+Magog', booking.directions_url)
