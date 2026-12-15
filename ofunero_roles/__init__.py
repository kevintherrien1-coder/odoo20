from . import models


def uninstall_hook(env):
    env['ir.access']._ofunero_restore_access_roles()
