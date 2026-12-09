from . import models


def _activate_mto_route(env):
    # Odoo archives "Replenish on Order (MTO)": a made-to-measure item (engraved
    # urn, printed bookmarks) needs it, with a vendor, to be bought per contract.
    if route := env.ref('stock.route_warehouse0_mto', raise_if_not_found=False):
        route.active = True
