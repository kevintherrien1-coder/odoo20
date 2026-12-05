from odoo import http
from odoo.http import request


class FuneralWebsiteDemo(http.Controller):

    @http.route('/avis-de-deces', type='http', auth='public', website=True, sitemap=True)
    def obituary_list(self, search='', **kwargs):
        search = (search or '').strip()[:100]
        obituaries = request.env.website._get_public_obituaries(search=search or None, limit=60)
        return request.render('funeral_website_demo.obituary_list', {
            'obituaries': obituaries,
            'search': search,
        })
