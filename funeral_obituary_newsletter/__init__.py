from . import models


def _post_init_hook(env):
    """Obituaries published before the install never go out in a newsletter.

    Only an obituary published from now on gets a publication date, and only
    those are sent: the first newsletter does not resend the whole website.
    """
    env['ofunero.funeral.case'].search([('obituary_published', '=', True)]).obituary_published_date = False
