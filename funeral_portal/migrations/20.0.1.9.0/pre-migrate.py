def migrate(cr, version):
    # Unsent invitation wizards (transient): the new message fields would be
    # computed on them before funeral_meeting's fields are loaded.
    cr.execute("DELETE FROM ofunero_family_invite")
