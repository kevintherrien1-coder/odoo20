from werkzeug.exceptions import NotFound

from odoo import http
from odoo.http import request

from .portal import NOTICE_KEY, FamilyPortal


class FamilyStepsPortal(FamilyPortal):

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        values['digest_enabled'] = member.digest_enabled
        if values['is_manager']:
            steps = self._get_family_steps(member)
            values['steps_summary'] = {
                'url': '%s/demarches' % values['family_url'],
                'count': len(steps),
                'done_count': len([step for step in steps if step['is_done']]),
            }
        return values

    def _get_family_steps(self, member):
        """The checklist of the manager's deceased, as plain values."""
        # sudo: the active steps and what is ticked for this deceased only.
        steps = request.env['ofunero.family.step'].sudo().search([])
        done = {
            record.step_id: record for record in request.env['ofunero.family.step.done'].sudo().search(
                [('deceased_id', '=', member.deceased_id.id)])
        }
        return [{
            'id': step.id,
            'name': step.name,
            'description': step.description or '',
            'url': step.url or '',
            'is_done': step in done,
            'done_date': done[step].done_date.strftime('%Y-%m-%d') if step in done else '',
            'done_by': done[step].done_by_id.name or '' if step in done else '',
        } for step in steps]

    @http.route('/my/defunt/<int:deceased_id>/demarches', type='http', auth='user', website=True,
                sitemap=False)
    def family_steps(self, deceased_id, **kwargs):
        member = self._get_family_member(deceased_id, manager=True)
        deceased = member.deceased_id
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'funeral_steps',
            'family_url': '/my/defunt/%d' % deceased.id,
            'deceased': {'name': deceased.name},
            'steps': self._get_family_steps(member),
            'notice': request.session.pop(NOTICE_KEY, None),
        })
        return request.render('funeral_portal.portal_family_steps', values)

    @http.route('/my/defunt/<int:deceased_id>/demarches/<int:step_id>', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_set_step(self, deceased_id, step_id, done='', **kwargs):
        member = self._get_family_member(deceased_id, manager=True)
        step = member.env['ofunero.family.step'].search([('id', '=', step_id)])
        if not step:
            raise NotFound()
        member._set_step_done(step, done == '1')
        return request.redirect('/my/defunt/%d/demarches#o_funeral_step_%d' % (deceased_id, step.id))

    @http.route('/my/defunt/<int:deceased_id>/courriels', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_set_digest(self, deceased_id, digest='', **kwargs):
        # Each relative chooses for themselves.
        member = self._get_family_member(deceased_id)
        member.digest_enabled = digest == '1'
        request.session[NOTICE_KEY] = {
            'block': 'digest',
            'level': 'success',
            'message': request.env._("Votre choix est enregistré."),
        }
        return request.redirect('/my/defunt/%d#o_funeral_portal_digest' % deceased_id)
