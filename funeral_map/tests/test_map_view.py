# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import datetime, time, timedelta

import pytz

from odoo.fields import Command
from odoo.tests import HttpCase, new_test_user, tagged

from odoo.addons.funeral_deceased.tests.common import EMPLOYEE_ROLE, staff_groups

TZ = 'America/Toronto'


@tagged('post_install', '-at_install')
class TestMapView(HttpCase):

    def test_transport_map_shows_transfers_to_do(self):
        new_test_user(self.env, login='map_dispatcher', tz=TZ,
                      groups=staff_groups(self.env, 'base.group_user,base.group_partner_manager', EMPLOYEE_ROLE))
        local_today = datetime.now(pytz.timezone(TZ)).date()
        employee = self.env['hr.employee'].create({'name': 'Alice Carte'})
        bookings = self.env['ofunero.room.booking']
        # Transfers already in the database would add markers (rolled back after the test).
        bookings.search([('event_type', '=', 'transfer'), ('state', '=', 'confirmed')]).action_cancel()
        # Two transfers today, one of yesterday not done (late), one of today already done.
        for index, (lat, lng, days) in enumerate([
                (45.27, -72.13, 0), (45.07, -72.43, 0), (45.47, -72.43, -1), (45.22, -72.20, 0)]):
            place = self.env['res.partner'].create({
                'name': 'Lieu carte %s' % index, 'is_funeral_location': True, 'funeral_location_type': 'hospital',
                'partner_latitude': lat, 'partner_longitude': lng})
            start = pytz.timezone(TZ).localize(
                datetime.combine(local_today + timedelta(days=days), time(10 + index))).astimezone(pytz.utc)
            bookings |= self.env['ofunero.room.booking'].create({
                'event_type': 'transfer', 'location_id': place.id, 'date_start': start.replace(tzinfo=None),
                'shift_ids': [Command.create({'resource_type': 'employee', 'employee_id': employee.id})]})
        late, done = bookings[2], bookings[3]
        done.action_mark_done()
        self.assertTrue(late.is_late)
        code = """(async () => {
            const wait = async (what, check) => {
                for (let i = 0; i < 100; i++) {
                    const result = check();
                    if (result) { return result; }
                    await new Promise((resolve) => setTimeout(resolve, 100));
                }
                throw new Error("timeout: " + what + " " + document.body.innerText.slice(0, 300));
            };
            const selector = ".o_leaflet_map_container .leaflet-marker-icon:not(.marker-cluster)";
            await wait("markers", () => document.querySelectorAll(selector).length >= 3);
            await new Promise((resolve) => setTimeout(resolve, 300));
            if (document.querySelectorAll(selector).length !== 3) {
                throw new Error("expected 3 markers, got " + document.querySelectorAll(selector).length);
            }
            const alerts = document.querySelectorAll(".o_funeral_map_marker_alert");
            if (alerts.length !== 1) { throw new Error("expected 1 late marker, got " + alerts.length); }
            // Leaflet may still be animating the first click: click until the popup opens.
            const popup = await wait("popup", () => {
                const found = document.querySelector(".o_leaflet_popup");
                if (!found) { alerts[0].click(); }
                return found;
            });
            if (!popup.innerText.startsWith("EN RETARD")) { throw new Error(popup.innerText); }
            if (!popup.innerText.includes("Équipe : ")) { throw new Error(popup.innerText); }
            if (!popup.querySelector("a[href^='https://www.google.com/maps/dir/']")) { throw new Error("no route link"); }
            const button = popup.querySelector(".o_funeral_map_button");
            if (!button || button.textContent !== "Transfert complété") { throw new Error("no done button"); }
            button.click();
            await wait("marker removed", () =>
                document.querySelectorAll(selector).length === 2
                && !document.querySelector(".o_funeral_map_marker_alert"));
            console.log("test successful");
        })().catch((error) => console.error(error.message || error));"""
        self.browser_js('/odoo/action-funeral_map.ofunero_room_booking_action_transport', code, login='map_dispatcher')
        late.invalidate_recordset()
        self.assertEqual(late.state, 'done')
