from urllib.parse import quote_plus

from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import (
    MONTHS_FR,
    WEEKDAYS_FR,
    DeceasedObituaryController,
    format_time_fr,
)


class FuneralEventObituaryController(DeceasedObituaryController):

    def _prepare_obituary_values(self, partner, **kwargs):
        values = super()._prepare_obituary_values(partner, **kwargs)
        values['events'] = self._get_obituary_events(partner)
        return values

    def _get_obituary_events(self, partner):
        # sudo: ofunero.service.event is not readable by the public user; only the
        # confirmed events of a published obituary are read, and only the
        # values below are exported to the page.
        events = request.env['ofunero.service.event'].sudo().search([
            ('deceased_id', '=', partner.id),
            ('state', '=', 'confirmed'),
        ], order='date_start asc, id asc')
        type_labels = dict(events._fields['event_type']._description_selection(request.env))
        result = []
        for event in events:
            start = self._to_local(event.date_start)
            end = self._to_local(event.date_end)
            hours = format_time_fr(start)
            if end:
                hours = '%s à %s' % (hours, format_time_fr(end))
            weekday = WEEKDAYS_FR[start.weekday()]
            month = MONTHS_FR[start.month - 1]
            result.append({
                'title': type_labels.get(event.event_type, event.event_type),
                'weekday': weekday,
                'day': start.day,
                'month': month,
                'datetime_iso': start.isoformat(timespec='minutes'),
                'when': '%s %d %s · %s' % (weekday.capitalize(), start.day, month, hours),
                'location': event.location or '',
                'map_url': 'https://www.google.com/maps/search/?api=1&query=%s'
                           % quote_plus(event.location or ''),
            })
        return result
