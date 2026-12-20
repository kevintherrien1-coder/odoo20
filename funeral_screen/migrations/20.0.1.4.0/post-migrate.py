def migrate(cr, version):
    # Every existing screen got the default type, 'room'. Those which showed a
    # free address, only used without a room, keep showing it.
    cr.execute("""
        UPDATE ofunero_screen
           SET screen_type = 'url'
         WHERE room_id IS NULL
           AND url IS NOT NULL
           AND url != ''
    """)
