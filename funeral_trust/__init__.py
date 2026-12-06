from . import models
from . import wizard


def _post_init_hook(env):
    """Open the trust register of the pre-arrangement contracts already confirmed."""
    orders = env['sale.order'].search([('is_prearrangement', '=', True), ('state', '=', 'sale')])
    env['ofunero.trust.account']._create_from_orders(orders)
