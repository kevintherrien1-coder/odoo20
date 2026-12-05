from odoo import models


class Website(models.Model):
    _inherit = 'website'

    def _get_public_obituaries(self, search=None, limit=None):
        """Published obituaries of the website's company, latest death first.

        Returns plain values only, never the sudo-ed records.
        """
        self.ensure_one()
        domain = [
            ('obituary_published', '=', True),
            ('is_deceased', '=', True),
            ('company_id', 'in', [False, self.company_id.id]),
        ]
        if search:
            domain.append(('partner_id.name', 'ilike', search))
        # sudo: the public user cannot read funeral cases; only the published
        # obituaries of deceased persons are listed, the same rule as the
        # obituary page (_is_case_visible), and only plain values leave here.
        cases = self.env['ofunero.funeral.case'].sudo().search(domain)
        cases = cases.sorted(lambda c: (c.death_date, c.id), reverse=True)
        if limit:
            cases = cases[:limit]
        return [{
            'name': case.partner_id._get_obituary_name(),
            'url': case.get_obituary_url(),
            'photo_url': '/avis-de-deces/%d/photo' % case.id if case.partner_id.image_128 else '',
            'initials': ''.join(part[:1] for part in (case.first_name, case.last_name) if part).upper(),
            'birth_year': case.birth_date.year if case.birth_date else '',
            'death_year': case.death_date.year if case.death_date else '',
            'city': case.city or '',
        } for case in cases]
