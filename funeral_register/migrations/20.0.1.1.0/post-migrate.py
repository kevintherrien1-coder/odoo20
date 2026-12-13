def migrate(cr, version):
    """Ashes in a columbarium used the cemetery of the meeting: move it to the columbarium."""
    cr.execute("""
        UPDATE ofunero_funeral_case
           SET columbarium_id = cemetery_id
         WHERE ashes_destination = 'columbarium' AND cemetery_id IS NOT NULL AND columbarium_id IS NULL
     RETURNING cemetery_id
    """)
    partner_ids = tuple({row[0] for row in cr.fetchall()})
    if partner_ids:
        cr.execute("UPDATE res_partner SET has_columbarium = TRUE WHERE id IN %s", (partner_ids,))
