def migrate(cr, version):
    # Unsent invitation wizards (transient): the new message fields would be
    # computed on them before funeral_meeting's fields are loaded (and the list
    # of relatives is new).
    cr.execute("DELETE FROM ofunero_family_invite")
