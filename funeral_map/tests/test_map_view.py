# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import datetime, time, timedelta

import pytz

from odoo import fields
from odoo.fields import Command
from odoo.tests import HttpCase, new_test_user, tagged

from odoo.addons.funeral_deceased.tests.common import EMPLOYEE_ROLE, staff_groups

TZ = 'America/Toronto'


@tagged('post_install', '-at_install')
class TestMapView(HttpCase):

    def test_transport_map_shows_transfers_to_do(self):
        new_test_user(self.env, login='map_dispatcher', tz=TZ,
                      groups=staff_groups(self.env, 'base.group_user,base.group_partner_manager', EMPLOYEE_ROLE))
        employee = self.env['hr.employee'].create({'name': 'Alice Carte'})
        bookings = self.env['ofunero.room.booking']
        # Transfers already in the database would add markers (rolled back after the test).
        bookings.search([('event_type', '=', 'transfer'), ('state', 'in', ('confirmed', 'in_progress'))]).action_cancel()
        # All relative to now: late by days (under way), late by hours, later today, done.
        now = fields.Datetime.now()
        for index, (lat, lng, delta) in enumerate([
                (45.47, -72.43, timedelta(days=-3)), (45.27, -72.13, timedelta(hours=-2)),
                (45.07, -72.43, timedelta(minutes=30)), (45.22, -72.20, timedelta(hours=-1))]):
            place = self.env['res.partner'].create({
                'name': 'Lieu carte %s' % index, 'is_funeral_location': True, 'funeral_location_type': 'hospital',
                'partner_latitude': lat, 'partner_longitude': lng})
            bookings |= self.env['ofunero.room.booking'].create({
                'event_type': 'transfer', 'location_id': place.id, 'date_start': now + delta,
                'shift_ids': [Command.create({'resource_type': 'employee', 'employee_id': employee.id})]})
        days_late, hours_late, future, done = bookings
        days_late.action_start()
        done.action_mark_done()
        self.assertTrue(days_late.is_late)
        self.assertTrue(hours_late.is_late)
        self.assertFalse(future.is_late)
        self.assertFalse(done.is_late)
        # The "À faire" filter keeps today only: near midnight, "later today" is tomorrow.
        local_tomorrow = datetime.combine(datetime.now(pytz.timezone(TZ)).date() + timedelta(days=1), time.min)
        future_shown = future.date_start < pytz.timezone(TZ).localize(local_tomorrow).astimezone(pytz.utc).replace(tzinfo=None)
        markers = 3 if future_shown else 2
        code = """(async () => {
            const markers = %(markers)s;
            const wait = async (what, check) => {
                for (let i = 0; i < 100; i++) {
                    const result = check();
                    if (result) { return result; }
                    await new Promise((resolve) => setTimeout(resolve, 100));
                }
                throw new Error("timeout: " + what + " " + document.body.innerText.slice(0, 300));
            };
            const selector = ".o_leaflet_map_container .leaflet-marker-icon:not(.marker-cluster)";
            await wait("markers", () => document.querySelectorAll(selector).length >= markers);
            await new Promise((resolve) => setTimeout(resolve, 300));
            if (document.querySelectorAll(selector).length !== markers) {
                throw new Error("expected " + markers + " markers, got " + document.querySelectorAll(selector).length);
            }
            const alerts = document.querySelectorAll(".o_funeral_map_marker_alert");
            if (alerts.length !== 2) { throw new Error("expected 2 late markers, got " + alerts.length); }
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
                document.querySelectorAll(selector).length === markers - 1
                && document.querySelectorAll(".o_funeral_map_marker_alert").length === 1);
            console.log("test successful");
        })().catch((error) => console.error(error.message || error));""" % {'markers': markers}
        self.browser_js('/odoo/action-funeral_map.ofunero_room_booking_action_transport', code, login='map_dispatcher')
        (days_late | hours_late).invalidate_recordset()
        self.assertEqual((days_late | hours_late).mapped('state').count('done'), 1)
