from odoo import api, SUPERUSER_ID

from odoo.addons.funeral_website_demo.hooks import _defer_ca_accounting


def migrate(cr, version):
    # The hand-made GST/QST taxes give way to l10n_ca: load the Canadian chart if the
    # company has no journal item yet, move the demo items to its taxes, archive the old ones.
    env = api.Environment(cr, SUPERUSER_ID, {})
    _defer_ca_accounting(env)
