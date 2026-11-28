from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _flag_company_location(env)
    _migrate_external_locations(env)


def _flag_company_location(env):
    locations = env['ofunero.room'].with_context(active_test=False).search([]).location_id
    if not locations:
        return
    locations.write({
        'is_funeral_location': True,
        'funeral_location_type': 'funeral_home',
        'is_internal_location': True,
    })
    # The room address (removed field) completes a location without a street.
    env.cr.execute("SELECT 1 FROM information_schema.columns "
                   "WHERE table_name = 'ofunero_room' AND column_name = 'address'")
    if env.cr.fetchone():
        for location in locations.filtered(lambda partner: not partner.street):
            env.cr.execute(
                "SELECT address FROM ofunero_room WHERE location_id = %s AND address != '' ORDER BY id LIMIT 1",
                [location.id],
            )
            row = env.cr.fetchone()
            if row:
                location.street = row[0]


def _migrate_external_locations(env):
    """Each free-text external location (removed field) becomes a location."""
    env.cr.execute("""
        SELECT location, array_agg(id)
          FROM ofunero_room_booking
         WHERE room_id IS NULL
           AND location_id IS NULL
         GROUP BY location
    """)
    for name, booking_ids in env.cr.fetchall():
        partner = env['res.partner'].create({
            'name': name or 'Lieu à préciser',
            'is_company': True,
            'is_funeral_location': True,
            'funeral_location_type': 'other',
        })
        env['ofunero.room.booking'].browse(booking_ids).write({'location_id': partner.id})
