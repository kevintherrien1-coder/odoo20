from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.http.stream import content_disposition
from odoo.tools.mimetypes import guess_mimetype

from odoo.addons.funeral_portal.controllers.portal import NOTICE_KEY, FamilyPortal
from odoo.addons.funeral_portal.models.ofunero_family_member import NAME_MAX_LENGTH

# A scanned copy is offered as it is only when it cannot run anything.
SAFE_MIMETYPES = ('application/pdf', 'image/png', 'image/jpeg')


class FamilyFormsPortal(FamilyPortal):

    # Access

    def _is_case_respondent(self, member):
        """Whether the visitor is the respondent of the case, the one who signs."""
        respondent = member.case_id.responsible_partner_id
        return bool(member.id and respondent and member.partner_id == respondent)

    def _can_see_forms(self, member):
        # The documents name the family and the deceased: managers and the respondent
        # only. An employee's preview (unsaved member, GET only) sees what they see.
        return not member.id or member.portal_role == 'manager' or self._is_case_respondent(member)

    def _get_family_forms(self, member):
        """The documents offered to the visitor (sudo-ed), in order."""
        if not self._can_see_forms(member):
            return request.env['ofunero.form']
        # sudo: portal users have no access right on the forms; limited to the visitor's case.
        return request.env['ofunero.form'].sudo().search([
            ('case_id', '=', member.case_id.id),
            ('family_visible', '=', True),
            ('state', 'in', ('to_sign', 'ready', 'done')),
        ]).filtered(lambda form: form.document or form.state == 'to_sign')

    def _get_family_form(self, member, form_id):
        form = self._get_family_forms(member).filtered(lambda form: form.id == form_id)
        if not form:
            raise NotFound()
        return form

    def _can_sign_form(self, member, form):
        return (self._is_case_respondent(member) and form.state == 'to_sign'
                and 'family' in form._get_missing_signers())

    # Values

    def _prepare_family_form_values(self, member, form, family_url):
        can_sign = self._can_sign_form(member, form)
        return {
            'id': form.id,
            'name': form.name,
            'description': form.type_id.family_description or '',
            'can_sign': can_sign,
            'waits_for_family': form.state == 'to_sign' and 'family' in form._get_missing_signers(),
            'waits_for_funeral_home': form.state == 'to_sign' and not can_sign
            and 'family' not in form._get_missing_signers(),
            'url': '%s/formulaires/%d' % (family_url, form.id),
            'pdf_url': '%s/formulaires/%d/pdf' % (family_url, form.id) if form.document else '',
        }

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        family_url = values['family_url']
        forms = self._get_family_forms(member)
        values['forms_summary'] = {
            'url': '%s/formulaires' % family_url,
            'count': len(forms),
        } if self._can_see_forms(member) else None
        # The employee's preview shows what the respondent will find on the home screen.
        to_sign = forms.filtered(lambda form: self._can_sign_form(member, form) or (
            not member.id and form.state == 'to_sign' and 'family' in form._get_missing_signers()))
        if to_sign:
            single = len(to_sign) == 1
            values['todos'].append({
                'sequence': 15,
                'title': request.env._("Un document attend votre signature") if single else request.env._(
                    "%s documents attendent votre signature", len(to_sign)),
                'text': request.env._("Le salon a préparé « %s ». Lisez-le, puis signez-le.", to_sign.name)
                if single else request.env._("Le salon les a préparés. Lisez-les, puis signez-les un à la fois."),
                'url': '%s/formulaires/%d' % (family_url, to_sign.id) if single else '%s/formulaires' % family_url,
                'button': request.env._("Lire et signer"),
            })
        return values

    # Pages

    @http.route('/my/defunt/<int:case_id>/formulaires', type='http', auth='user', website=True, sitemap=False)
    def family_forms(self, case_id, **kwargs):
        member = self._get_family_member(case_id)
        if not self._can_see_forms(member):
            raise NotFound()
        values = self._prepare_family_screen_values(member, back_path='/autres')
        values['forms'] = [self._prepare_family_form_values(member, form, values['family_url'])
                           for form in self._get_family_forms(member)]
        return self._render_screen('funeral_forms.portal_family_forms', values)

    @http.route('/my/defunt/<int:case_id>/formulaires/<int:form_id>', type='http', auth='user', website=True,
                sitemap=False)
    def family_form(self, case_id, form_id, **kwargs):
        """The text of the document, and its signature for the respondent."""
        member = self._get_family_member(case_id)
        form = self._get_family_form(member, form_id)
        values = self._prepare_family_screen_values(member, back_path='/formulaires')
        values.update({
            'form_values': self._prepare_family_form_values(member, form, values['family_url']),
            'signer_name': member.partner_id.name or '',
            # The text of the document is the template of its PDF.
            'form': form,
            'values': form._get_document_values(),
        })
        return self._render_screen('funeral_forms.portal_family_form', values)

    @http.route('/my/defunt/<int:case_id>/formulaires/<int:form_id>/signer', type='jsonrpc', auth='user',
                website=True)
    def family_form_sign(self, case_id, form_id, name=None, signature=None):
        member = self._get_family_member(case_id)
        form = self._get_family_form(member, form_id)
        if not self._can_sign_form(member, form):
            raise NotFound()
        name = (name or '').strip()[:NAME_MAX_LENGTH]
        if not name or not signature:
            return {'error': request.env._("Écrivez votre nom et signez dans le cadre.")}
        relation = dict(member._fields['relation']._description_selection(request.env)).get(member.relation, '')
        try:
            form._sign('family', name, signature, relation=relation, ip=request.httprequest.remote_addr)
        except UserError as error:
            return {'error': error.args[0]}
        except (TypeError, ValueError):
            return {'error': request.env._("Signature invalide.")}
        request.session[NOTICE_KEY] = {
            'level': 'success',
            'message': request.env._("C'est signé. Merci."),
        }
        return {'force_refresh': True, 'redirect_url': '/my/defunt/%d/formulaires' % case_id}

    @http.route('/my/defunt/<int:case_id>/formulaires/<int:form_id>/pdf', type='http', auth='user', sitemap=False)
    def family_form_pdf(self, case_id, form_id, **kwargs):
        member = self._get_family_member(case_id)
        form = self._get_family_form(member, form_id)
        if not form.document:
            raise NotFound()
        content = form.document.content
        mimetype = guess_mimetype(content)
        if mimetype not in SAFE_MIMETYPES:
            mimetype = 'application/octet-stream'
        return request.make_response(content, headers=[
            ('Content-Type', mimetype),
            ('X-Content-Type-Options', 'nosniff'),
            ('Content-Length', str(len(content))),
            ('Content-Disposition', content_disposition(form.document_name or 'document.pdf')),
            ('Cache-Control', 'private, no-store'),
        ])
