from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.funeral_portal.models.ofunero_family_declaration import (
    ADDRESS_MAX_LENGTH,
    DECLARATION_DATE_FIELDS,
    DECLARATION_TEXT_FIELDS,
    FAMILY_FIELDS,
)
from odoo.addons.funeral_portal.models.ofunero_family_edit import OLDEST_DATE
from odoo.addons.funeral_portal.models.ofunero_family_member import EMAIL_MAX_LENGTH

from .portal import NOTICE_KEY, FamilyPortal


class FamilyDeclarationPortal(FamilyPortal):

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        if values['is_manager']:
            declaration = member._get_declaration()
            values['declaration_summary'] = {
                'url': '%s/declaration' % values['family_url'],
                'state': declaration.state if declaration else '',
            }
        return values

    def _prepare_declaration_values(self, member, post=None, notice=None):
        """Values of the declaration page. ``post`` keeps what was typed when
        it could not be saved.
        """
        declaration = member._get_declaration()
        Declaration = declaration.browse()
        if post is None:
            if declaration:
                current = {name: declaration[name] for name in FAMILY_FIELDS}
                if declaration.state == 'draft':
                    # What the file of the deceased knows is not asked again.
                    for name, value in declaration._get_deceased_values(member.deceased_id).items():
                        current[name] = current[name] or value
            else:
                current = member._get_declaration_defaults()
            form = {}
            for name in FAMILY_FIELDS:
                value = current.get(name)
                if value and name in DECLARATION_DATE_FIELDS:
                    value = value.isoformat()
                form[name] = value or ''
        else:
            form = {name: post.get(name, '') for name in FAMILY_FIELDS}
        deceased = member.deceased_id
        values = self._prepare_portal_layout_values()
        values.update({
            'page_name': 'funeral_declaration',
            'family_url': '/my/defunt/%d' % deceased.id,
            'deceased': {'name': deceased.name},
            'declaration_form': form,
            'declaration_state': declaration.state if declaration else '',
            'is_readonly': bool(declaration) and declaration.state != 'draft',
            'sex_choices': Declaration._fields['sex']._description_selection(request.env),
            'marital_choices': Declaration._fields['marital_status']._description_selection(request.env),
            'max_lengths': {
                **DECLARATION_TEXT_FIELDS,
                'last_address': ADDRESS_MAX_LENGTH,
                'declarant_email': EMAIL_MAX_LENGTH,
            },
            'oldest_date': OLDEST_DATE.isoformat(),
            'today': fields.Date.context_today(deceased).isoformat(),
            'notice': notice,
        })
        return values

    def _render_declaration(self, values):
        response = request.render('funeral_portal.portal_family_declaration', values)
        # Personal information: never kept by the browser or a proxy.
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/my/defunt/<int:deceased_id>/declaration', type='http', auth='user', website=True,
                methods=['GET', 'POST'], sitemap=False)
    def family_declaration(self, deceased_id, **post):
        member = self._get_family_member(deceased_id, manager=True)
        if request.httprequest.method != 'POST':
            notice = request.session.pop(NOTICE_KEY, None)
            return self._render_declaration(self._prepare_declaration_values(member, notice=notice))
        action = post.get('action', 'save')
        try:
            with request.env.cr.savepoint():
                missing = member._manager_save_declaration(post, action)
        except UserError as error:
            notice = {'block': 'declaration', 'level': 'danger', 'message': error.args[0]}
            return self._render_declaration(self._prepare_declaration_values(member, post=post, notice=notice))
        if missing:
            level = 'warning'
            message = request.env._(
                "Le brouillon est enregistré. Avant de soumettre, complétez : %s.", ', '.join(missing))
        elif action == 'submit':
            level, message = 'success', request.env._("La déclaration est transmise au salon.")
        else:
            level, message = 'success', request.env._("Le brouillon est enregistré.")
        request.session[NOTICE_KEY] = {'block': 'declaration', 'level': level, 'message': message}
        return request.redirect('/my/defunt/%d/declaration' % deceased_id)
