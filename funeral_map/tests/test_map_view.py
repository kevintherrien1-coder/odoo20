# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import datetime, time

import pytz

from odoo.fields import Command
from odoo.tests import HttpCase, new_test_user, tagged

TZ = 'America/Toronto'


@tagged('post_install', '-at_install')
class TestMapView(HttpCase):

    def test_transport_map_shows_todays_transfers(self):
        new_test_user(self.env, login='map_dispatcher', tz=TZ, groups='base.group_user,base.group_partner_manager')
        local_today = datetime.now(pytz.timezone(TZ)).date()
        employee = self.env['hr.employee'].create({'name': 'Alice Carte'})
        for index, (lat, lng) in enumerate([(45.27, -72.13), (45.26, -72.16)]):
            place = self.env['res.partner'].create({
                'name': 'Lieu carte %s' % index, 'is_funeral_location': True, 'funeral_location_type': 'hospital',
                'partner_latitude': lat, 'partner_longitude': lng})
            start = pytz.timezone(TZ).localize(datetime.combine(local_today, time(10 + index))).astimezone(pytz.utc)
            self.env['ofunero.room.booking'].create({
                'event_type': 'transfer', 'location_id': place.id, 'date_start': start.replace(tzinfo=None),
                'shift_ids': [Command.create({'resource_type': 'employee', 'employee_id': employee.id})]})
        code = """(async () => {
            const wait = async (what, check) => {
                for (let i = 0; i < 100; i++) {
                    const result = check();
                    if (result) { return result; }
                    await new Promise((resolve) => setTimeout(resolve, 100));
                }
                throw new Error("timeout: " + what + " " + document.body.innerText.slice(0, 300));
            };
            const markers = await wait("markers", () => {
                const found = document.querySelectorAll(".o_leaflet_map_container .leaflet-marker-icon:not(.marker-cluster)");
                return found.length >= 2 && found;
            });
            // Leaflet may still be animating the first click: click until the popup opens.
            const popup = await wait("popup", () => {
                const found = document.querySelector(".o_leaflet_popup");
                if (!found) { markers[0].click(); }
                return found;
            });
            if (!popup.innerText.includes("Équipe : ")) { throw new Error(popup.innerText); }
            if (!popup.querySelector("a[href^='https://www.google.com/maps/dir/']")) { throw new Error("no route link"); }
            console.log("test successful");
        })().catch((error) => console.error(error.message || error));"""
        self.browser_js('/odoo/action-funeral_map.ofunero_room_booking_action_transport', code, login='map_dispatcher')
