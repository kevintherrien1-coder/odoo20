from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.funeral_family.models.ofunero_death_declaration import FAMILY_REQUIRED_FIELDS
from odoo.addons.funeral_portal.models.ofunero_family_declaration import (
    ADDRESS_MAX_LENGTH,
    DECLARATION_DATE_FIELDS,
    DECLARATION_TEXT_FIELDS,
    FAMILY_FIELDS,
)
from odoo.addons.funeral_portal.models.ofunero_family_edit import OLDEST_DATE
from odoo.addons.funeral_portal.models.ofunero_family_member import EMAIL_MAX_LENGTH

from .portal import NOTICE_KEY, FamilyPortal

# The questions of the declaration, one screen each: (fields, kinds). The
# words are in _get_declaration_steps.
DECLARATION_STEP_FIELDS = (
    ('first_name', 'last_name', 'birth_name', 'sex', 'birth_date', 'birth_place'),
    ('last_address', 'death_date', 'death_time', 'death_place'),
    ('marital_status', 'union_date', 'union_place', 'dissolution_date', 'judgment_number', 'dissolution_place'),
    ('spouse_first_name', 'spouse_birth_name', 'spouse_birth_date', 'spouse_birth_place', 'spouse_unknown'),
    ('father_first_name', 'father_last_name', 'mother_first_name', 'mother_birth_name'),
    ('declarant_name', 'declarant_relation', 'declarant_phone', 'declarant_email'),
)
FIELD_KINDS = {
    **dict.fromkeys(DECLARATION_DATE_FIELDS, 'date'),
    'sex': 'select',
    'marital_status': 'select',
    'last_address': 'textarea',
    'death_time': 'time',
    'declarant_phone': 'tel',
    'declarant_email': 'email',
    'spouse_unknown': 'checkbox',
}
# Screen 0 explains, screens 1 to 6 ask, the last one checks and sends.
REVIEW_STEP = len(DECLARATION_STEP_FIELDS) + 1


class FamilyDeclarationPortal(FamilyPortal):

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        if values['is_manager']:
            declaration = member._get_declaration()
            state = declaration.state if declaration else ''
            values['declaration_summary'] = {
                'url': '%s/declaration' % values['family_url'],
                'state': state,
            }
            if values['deceased']['is_deceased'] and state in ('', 'draft'):
                values['todos'].append({
                    'sequence': 20,
                    'title': request.env._("La déclaration de décès"),
                    'text': request.env._(
                        "Le salon a besoin de quelques renseignements pour déclarer le décès. "
                        "On vous pose les questions une à la fois."),
                    'url': values['declaration_summary']['url'],
                    'button': (
                        request.env._("Continuer la déclaration") if state
                        else request.env._("Remplir la déclaration de décès")),
                })
        return values

    def _get_declaration_steps(self, first_name):
        """The words of each question of the declaration."""
        labels = {
            'first_name': request.env._("Prénom"),
            'last_name': request.env._("Nom de famille"),
            'birth_name': request.env._("Nom à la naissance, s'il était différent"),
            'sex': request.env._("Sexe inscrit à l'acte de naissance"),
            'birth_date': request.env._("Date de naissance"),
            'birth_place': request.env._("Lieu de naissance (ville)"),
            'last_address': request.env._("Dernière adresse complète"),
            'death_date': request.env._("Date du décès"),
            'death_time': request.env._("Heure du décès, si vous la connaissez"),
            'death_place': request.env._("Lieu du décès (hôpital, résidence, domicile…)"),
            'marital_status': request.env._("Situation"),
            'union_date': request.env._("Date du mariage ou de l'union"),
            'union_place': request.env._("Lieu du mariage ou de l'union"),
            'dissolution_date': request.env._("Date du divorce, s'il y a lieu"),
            'judgment_number': request.env._("Numéro du jugement de divorce (au Québec)"),
            'dissolution_place': request.env._("Province ou pays du divorce, si hors Québec"),
            'spouse_first_name': request.env._("Son prénom"),
            'spouse_birth_name': request.env._("Son nom de famille à la naissance"),
            'spouse_birth_date': request.env._("Sa date de naissance"),
            'spouse_birth_place': request.env._("Son lieu de naissance"),
            'spouse_unknown': request.env._("Je ne connais pas ces renseignements"),
            'father_first_name': request.env._("Prénom du père (ou premier parent)"),
            'father_last_name': request.env._("Nom de famille du père"),
            'mother_first_name': request.env._("Prénom de la mère (ou second parent)"),
            'mother_birth_name': request.env._("Nom de famille de la mère à la naissance"),
            'declarant_name': request.env._("Votre nom complet"),
            'declarant_relation': request.env._("Votre lien avec %s", first_name),
            'declarant_phone': request.env._("Votre téléphone"),
            'declarant_email': request.env._("Votre courriel"),
        }
        texts = (
            (request.env._("Qui était %s ?", first_name),
             request.env._("Recopiez-les du certificat de naissance, si vous l'avez.")),
            (request.env._("Quand et où le décès a-t-il eu lieu ?"), ''),
            (request.env._("La personne était-elle mariée ou en union civile ?"),
             request.env._(
                 "Indiquez le dernier mariage ou la dernière union civile. L'union de fait n'en est pas "
                 "un : choisissez alors « Célibataire » ou la situation du dernier mariage.")),
            (request.env._("Qui était son conjoint ou son ex-conjoint ?"),
             request.env._("Pour un mariage ou une union civile seulement. Sinon, passez cette question.")),
            (request.env._("Qui étaient ses parents ?"), ''),
            (request.env._("Et vous, qui faites la déclaration ?"),
             request.env._("Le salon vous appellera s'il lui manque quelque chose.")),
        )
        return [{
            'number': number,
            'question': question,
            'help': help_text,
            'fields': [{
                'name': name,
                'label': labels[name],
                'kind': FIELD_KINDS.get(name, 'text'),
                'required': name in FAMILY_REQUIRED_FIELDS,
            } for name in names],
        } for number, ((question, help_text), names) in enumerate(zip(texts, DECLARATION_STEP_FIELDS), start=1)]

    def _prepare_declaration_values(self, member, post=None, notice=None, step=0, focus='', from_review=False):
        """Values of the declaration screens. ``post`` keeps what was typed when
        it could not be saved. ``focus`` names the answer to put the cursor in,
        ``from_review`` brings the screen back to the last one once saved.
        """
        declaration = member._get_declaration()
        Declaration = declaration.browse()
        if post is None:
            if declaration:
                current = {name: declaration[name] for name in FAMILY_FIELDS}
                if declaration.state == 'draft':
                    # What the file of the deceased knows is not asked again.
                    for name, value in declaration._get_deceased_values(member.case_id).items():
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
        is_readonly = bool(declaration) and declaration.state != 'draft'
        deceased = member.case_id
        first_name = deceased.partner_id.first_name or deceased.deceased_name
        choices = {
            'sex': Declaration._fields['sex']._description_selection(request.env),
            'marital_status': Declaration._fields['marital_status']._description_selection(request.env),
        }
        steps = self._get_declaration_steps(first_name)
        # The answers, as read on the last screen, and those still needed to
        # send it, each one a link to its own screen and answer.
        declaration_url = '/my/defunt/%d/declaration' % deceased.id
        choice_labels = {name: dict(options) for name, options in choices.items()}
        missing = []
        for question in steps:
            for field in question['fields']:
                value = form[field['name']]
                field['missing'] = field['required'] and not value and not is_readonly
                if field['missing']:
                    field['fix_url'] = '%s?etape=%d&champ=%s&retour=1' % (
                        declaration_url, question['number'], field['name'])
                    missing.append(field)
                if field['kind'] == 'checkbox':
                    value = request.env._("Oui") if value else ''
                elif field['kind'] == 'select':
                    value = choice_labels[field['name']].get(value, '')
                field['display'] = value
        values = self._prepare_family_screen_values(member, back_path='/autres')
        step = REVIEW_STEP if is_readonly else max(0, min(step, REVIEW_STEP))
        if 0 < step:
            values['back_url'] = None
        values.update({
            'notice': notice if notice is not None else values['notice'],
            'declaration_url': '%s/declaration' % values['family_url'],
            'declaration_form': form,
            'declaration_state': declaration.state if declaration else '',
            'is_readonly': is_readonly,
            'steps': steps,
            'step': step,
            'step_count': len(steps),
            'review_step': REVIEW_STEP,
            'question': steps[step - 1] if 0 < step < REVIEW_STEP else None,
            'missing_fields': missing,
            'focus_field': focus,
            # The last question goes to the last screen anyway.
            'from_review': from_review and 0 < step < len(steps),
            'choices': choices,
            'max_lengths': {
                **DECLARATION_TEXT_FIELDS,
                'last_address': ADDRESS_MAX_LENGTH,
                'declarant_email': EMAIL_MAX_LENGTH,
            },
            'oldest_date': OLDEST_DATE.isoformat(),
            'today': fields.Date.context_today(deceased).isoformat(),
        })
        return values

    def _render_declaration(self, values):
        response = request.render('funeral_portal.portal_family_declaration', values)
        # Personal information: never kept by the browser or a proxy.
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/my/defunt/<int:case_id>/declaration', type='http', auth='user', website=True,
                methods=['GET', 'POST'], sitemap=False)
    def family_declaration(self, case_id, etape='', champ='', retour='', **post):
        member = self._get_family_member(case_id, manager=True)
        url = '/my/defunt/%d/declaration' % case_id
        from_review = retour == '1'
        if request.httprequest.method != 'POST':
            step = int(etape) if etape.isdecimal() else 0
            focus = champ if champ in FAMILY_FIELDS else ''
            return self._render_declaration(self._prepare_declaration_values(
                member, step=step, focus=focus, from_review=from_review))
        # Screen by screen, or the whole form at once (no "etape").
        step = int(etape) if etape.isdecimal() else REVIEW_STEP
        action = post.get('action', 'save')
        if etape and step != 4 and 'spouse_unknown' not in post:
            # This screen does not show the box: it keeps its value.
            declaration = member._get_declaration()
            post['spouse_unknown'] = '1' if declaration and declaration.spouse_unknown else ''
        model_action = action if action in ('fill', 'submit') else 'save'
        try:
            with request.env.cr.savepoint():
                missing = member._manager_save_declaration(post, model_action)
        except UserError as error:
            notice = {'block': 'declaration', 'level': 'danger', 'message': error.args[0]}
            return self._render_declaration(self._prepare_declaration_values(
                member, post=post, notice=notice, step=step, from_review=from_review))
        if action == 'next' and from_review:
            return request.redirect('%s?etape=%d' % (url, REVIEW_STEP))
        if action == 'next':
            return request.redirect('%s?etape=%d' % (url, min(step + 1, REVIEW_STEP)))
        if action == 'back':
            return request.redirect('%s?etape=%d' % (url, max(step - 1, 1)))
        if missing:
            level = 'warning'
            # The last screen lists them, each one a link to its answer.
            message = request.env._(
                "Vos réponses sont gardées, mais il en manque encore pour envoyer la déclaration. "
                "Touchez une réponse manquante pour la remplir.")
        elif action == 'submit':
            level, message = 'success', request.env._(
                "Merci. La déclaration est transmise au salon. Il vous appellera s'il manque quelque chose.")
        elif action == 'stop':
            level, message = 'success', request.env._(
                "Vos réponses sont gardées. Vous pourrez continuer quand vous voudrez.")
        else:
            level, message = 'success', request.env._("Le brouillon est enregistré.")
        request.session[NOTICE_KEY] = {'block': 'declaration', 'level': level, 'message': message}
        if action == 'submit' and not missing:
            return request.redirect('/my/defunt/%d/merci' % case_id)
        if action == 'stop':
            return request.redirect('/my/defunt/%d/merci' % case_id)
        return request.redirect('%s?etape=%d' % (url, step))
