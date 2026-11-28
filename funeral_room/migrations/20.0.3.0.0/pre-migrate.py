from odoo.tools import sql


def migrate(cr, version):
    """Existing rooms belong to the funeral home itself: attach them, and their
    bookings, to the company partner before the new columns become required."""
    sql.create_column(cr, 'ofunero_room', 'location_id', 'int4')
    cr.execute("""
        UPDATE ofunero_room
           SET location_id = (SELECT partner_id FROM res_company ORDER BY id LIMIT 1)
    """)
    sql.create_column(cr, 'ofunero_room_booking', 'location_id', 'int4')
    cr.execute("""
        UPDATE ofunero_room_booking booking
           SET location_id = room.location_id
          FROM ofunero_room room
         WHERE room.id = booking.room_id
    """)
