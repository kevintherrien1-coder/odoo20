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
            values['steps_summary']['done_label'] = self._get_steps_done_label(
                values['steps_summary']['done_count'], len(steps))
        return values

    def _get_steps_done_label(self, done_count, count):
        if done_count == 1:
            return request.env._("1 faite sur %s", count)
        return request.env._("%(done)s faites sur %(count)s", done=done_count, count=count)

    def _get_family_steps(self, member):
        """The checklist of the manager's deceased, as plain values."""
        # sudo: the active steps and what is ticked for this deceased only.
        steps = request.env['ofunero.family.step'].sudo().search([])
        done = {
            record.step_id: record for record in request.env['ofunero.family.step.done'].sudo().search(
                [('case_id', '=', member.case_id.id)])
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

    @http.route('/my/defunt/<int:case_id>/demarches', type='http', auth='user', website=True,
                sitemap=False)
    def family_steps(self, case_id, n='', liste='', **kwargs):
        """The next step to do, alone on its screen; the whole list on request."""
        member = self._get_family_member(case_id, manager=True)
        values = self._prepare_family_screen_values(member, back_path='/autres')
        steps = self._get_family_steps(member)
        open_steps = [step for step in steps if not step['is_done']]
        current = next((step for step in steps if n.isdecimal() and step['id'] == int(n)), None)
        current = current or (open_steps[0] if open_steps else None)
        later = None
        if current and not current['is_done']:
            # The next step left to do, after this one, round the list.
            position = open_steps.index(current)
            others = open_steps[position + 1:] + open_steps[:position]
            later = others[0] if others else None
        values.update({
            'done_label': self._get_steps_done_label(len(steps) - len(open_steps), len(steps)),
            'done_short': (request.env._("1 déjà faite") if len(steps) - len(open_steps) == 1
                           else request.env._("%s déjà faites", len(steps) - len(open_steps))),
            'steps': steps,
            'show_list': bool(liste),
            'current_step': current,
            'later_step': later,
            # Its place in the list: the counter of what is done is apart.
            'current_position': steps.index(current) + 1 if current else 0,
            'done_count': len(steps) - len(open_steps),
            'progress': round(100 * (len(steps) - len(open_steps)) / len(steps)) if steps else 0,
        })
        return self._render_screen('funeral_portal.portal_family_steps', values)

    @http.route('/my/defunt/<int:case_id>/demarches/<int:step_id>', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_set_step(self, case_id, step_id, done='', liste='', **kwargs):
        member = self._get_family_member(case_id, manager=True)
        step = member.env['ofunero.family.step'].search([('id', '=', step_id)])
        if not step:
            raise NotFound()
        member._set_step_done(step, done == '1')
        if liste:
            return request.redirect('/my/defunt/%d/demarches?liste=1#o_funeral_step_%d' % (case_id, step.id))
        return request.redirect('/my/defunt/%d/demarches' % case_id)

    @http.route('/my/defunt/<int:case_id>/courriels', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_set_digest(self, case_id, digest='', **kwargs):
        # Each relative chooses for themselves.
        member = self._get_family_member(case_id)
        member.digest_enabled = digest == '1'
        request.session[NOTICE_KEY] = {
            'block': 'digest',
            'level': 'success',
            'message': request.env._("Votre choix est enregistré."),
        }
        return request.redirect('/my/defunt/%d/autres#o_funeral_portal_digest' % case_id)
