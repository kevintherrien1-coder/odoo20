from urllib.parse import quote_plus

from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import (
    MONTHS_FR,
    WEEKDAYS_FR,
    DeceasedObituaryController,
    format_time_fr,
)


class RoomBookingObituaryController(DeceasedObituaryController):

    def _prepare_obituary_values(self, partner, **kwargs):
        values = super()._prepare_obituary_values(partner, **kwargs)
        values['events'] = self._get_obituary_events(partner)
        return values

    def _get_obituary_events(self, partner):
        # sudo: ofunero.room.booking is not readable by the public user; only the
        # bookings of a published obituary that are marked to be shown are read,
        # and only the values below are exported to the page.
        bookings = request.env['ofunero.room.booking'].sudo().search([
            ('deceased_id', '=', partner.id),
            ('show_on_obituary', '=', True),
            ('state', '=', 'confirmed'),
        ], order='date_start asc, id asc')
        return [self._prepare_obituary_booking_values(booking) for booking in bookings]

    def _prepare_obituary_booking_values(self, booking):
        """Plain values of one gathering card; ``booking`` is sudo-ed."""
        type_labels = dict(booking._fields['event_type']._description_selection(request.env))
        start = self._to_local(booking.date_start)
        end = self._to_local(booking.date_end)
        hours = format_time_fr(start)
        if end:
            hours = '%s à %s' % (hours, format_time_fr(end))
        weekday = WEEKDAYS_FR[start.weekday()]
        month = MONTHS_FR[start.month - 1]
        location = booking.location_id
        address = ', '.join(filter(None, [
            location.street, location.street2, location.city,
            location.state_id.code, location.zip,
        ]))
        return {
            'title': type_labels.get(booking.event_type, 'Rassemblement'),
            'weekday': weekday,
            'day': start.day,
            'month': month,
            'datetime_iso': start.isoformat(timespec='minutes'),
            'when': '%s %d %s · %s' % (weekday.capitalize(), start.day, month, hours),
            'location': location.name,
            'room': booking.room_id.name or '',
            'address': address,
            'map_url': 'https://www.google.com/maps/search/?api=1&query=%s'
                       % quote_plus(', '.join(filter(None, [location.name, address]))),
        }
