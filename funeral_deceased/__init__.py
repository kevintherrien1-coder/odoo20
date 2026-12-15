from . import models
from . import controllers


def _post_init_hook(env):
    env['res.partner']._ofunero_set_default_lang()
