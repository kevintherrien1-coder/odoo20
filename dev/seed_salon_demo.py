"""Presentable fictitious cases for the demo of Les Trois-Saules (demo.ofunero.com).

Run in the Odoo shell of a demo database where funeral_website_demo is installed,
never in the database of a real funeral home. Safe to run again: records are
found by name. Passwords are read from the environment (DEMO_ADMIN, DEMO_DIRECTION,
DEMO_CONSEILLER, DEMO_FAMILLE) and never printed.
"""
import os
from datetime import datetime, timedelta

from odoo import Command, fields

if len('é') != 1:
    raise SystemExit("Read this file as UTF-8 (PYTHONUTF8=1).")
if not env['ir.module.module'].search_count([('name', '=', 'funeral_website_demo'), ('state', '=', 'installed')]):  # noqa: F821
    raise SystemExit("Demo databases only (funeral_website_demo is not installed).")

env = env(context=dict(env.context, lang='fr_CA', tz='America/Toronto', mail_notrack=True, no_reset_password=True))  # noqa: F821
today = fields.Date.today()


def step(label, function):
    try:
        with env.cr.savepoint():
            result = function()
        print('OK  ', label)
        return result
    except Exception as error:  # keep going: each record is independent
        print('FAIL', label, '-', type(error).__name__, str(error)[:300].replace('\n', ' '))


def one(model, domain, values):
    return env[model].with_context(active_test=False).search(domain, limit=1) or env[model].create(values)


def at(days, hour, minute=0):
    """Local Quebec time as naive UTC."""
    import pytz
    local = pytz.timezone('America/Toronto').localize(datetime.combine(today + timedelta(days=days), datetime.min.time())
                                                      + timedelta(hours=hour, minutes=minute))
    return local.astimezone(pytz.utc).replace(tzinfo=None)


def account(login, name, email, password, groups):
    user = env['res.users'].with_context(active_test=False).search([('login', '=', login)])
    if not user:
        user = env['res.users'].create({'name': name, 'login': login, 'email': email, 'lang': 'fr_CA',
                                        'tz': 'America/Toronto',
                                        'group_ids': [Command.set([env.ref(group).id for group in groups])]})
    if password:
        user.password = password
    return user


def accounts():
    admin = env.ref('base.user_admin')
    admin.write({'lang': 'fr_CA', 'tz': 'America/Toronto'})
    if os.environ.get('DEMO_ADMIN'):
        admin.password = os.environ['DEMO_ADMIN']
    return (
        account('direction', 'Claire Morin', 'direction@trois-saules.test', os.environ.get('DEMO_DIRECTION'),
                ['base.group_user', 'ofunero_roles.group_manager']),
        account('conseiller', 'Julie Gagnon', 'julie@trois-saules.test', os.environ.get('DEMO_CONSEILLER'),
                ['base.group_user', 'ofunero_roles.group_advisor']),
        account('famille', 'Isabelle Tremblay', 'isabelle@exemple.test', os.environ.get('DEMO_FAMILLE'),
                ['base.group_portal']),
    )


def company():
    # Shown on the site, the portal and the documents
    env.company.write({'name': 'Maison funéraire Les Trois-Saules', 'street': '1450, chemin des Saules', 'city': 'Val-des-Saules',
                       'state_id': env.ref('base.state_ca_qc').id, 'country_id': env.ref('base.ca').id,
                       'phone': '418 555-0142', 'email': 'info@trois-saules.test'})
    env.company.partner_id.write({'lang': 'fr_CA', 'tz': 'America/Toronto'})
    url = os.environ.get('DEMO_URL')
    if url:
        parameters = env['ir.config_parameter']
        parameters.set_str('web.base.url', url)
        parameters.set_bool('web.base.url.freeze', True)


step('company', company)
direction, advisor, family_user = step('accounts', accounts)
step('advisor employee', lambda: env['hr.employee'].search([('name', '=', 'Julie Gagnon')], limit=1).write({'user_id': advisor.id}))
home = env['res.partner'].search([('is_funeral_location', '=', True), ('name', 'ilike', 'Trois-Saules')], limit=1)
church = env['res.partner'].search([('is_funeral_location', '=', True), ('name', 'ilike', 'Église du Village')], limit=1)
cemetery = env['res.partner'].search([('is_funeral_location', '=', True), ('name', 'ilike', 'Cimetière des Saules')], limit=1)
hospital = env['res.partner'].search([('is_funeral_location', '=', True), ('name', 'ilike', 'Hôpital du Val')], limit=1)
rooms = {name: step('room ' + name, lambda name=name: one('ofunero.room', [('name', '=', name)], {'name': name, 'location_id': home.id}))
         for name in ('Salon Érable', 'Salon Saule')}


def package(name):
    return env['sale.order.template'].search([('name', '=', name)], limit=1)


def case(first, last, values):
    return one('ofunero.funeral.case', [('partner_id.name', '=', '%s %s' % (first, last))],
               dict({'first_name': first, 'last_name': last, 'user_id': advisor.id}, **values))


def booking(record, name, kind, start, end, room=None, location=None):
    values = {'name': name, 'case_id': record.id, 'event_type': kind, 'date_start': start, 'date_end': end}
    if room:
        values['room_id'] = room.id
    if location:
        values['location_id'] = location.id
    return one('ofunero.room.booking', [('case_id', '=', record.id), ('name', '=', name)], values)


def member(record, first, last, relation, **values):
    return one('ofunero.family.member', [('case_id', '=', record.id), ('partner_id', '=', values['partner_id'])]
               if values.get('partner_id') else [('case_id', '=', record.id), ('first_name', '=', first), ('last_name', '=', last)],
               dict({'case_id': record.id, 'relation': relation},
                    **({} if values.get('partner_id') else {'first_name': first, 'last_name': last}), **values))


def contract(record, partner, template, confirm=True):
    if record.sale_order_ids:
        return record.sale_order_ids[:1]
    record.write({'responsible_partner_id': partner.id, 'meeting_package_id': package(template).id})
    record.action_open_meeting_contract()
    order = record.sale_order_ids[:1]
    if confirm and order:
        order.action_confirm()
    return order


def person(name, email):
    return one('res.partner', [('name', '=', name)], {'name': name, 'email': email, 'lang': 'fr_CA',
                                                      'city': 'Magog', 'state_id': env.ref('base.state_ca_qc').id,
                                                      'country_id': env.ref('base.ca').id})


# 1. The main story: service in two days, family portal, notice online
marguerite = step('case Marguerite', lambda: case('Marguerite', 'Tremblay', {
    'stage': 'service', 'birth_date': '1941-05-17', 'death_date': today - timedelta(days=4), 'birth_place': 'Sherbrooke',
    'disposition_type': 'cremation', 'exposition_kind': 'urn', 'ceremony_kind': 'secular', 'obituary_published': True,
    'obituary_html': "<p>Entourée de l'amour des siens, Marguerite Tremblay s'est éteinte paisiblement à l'âge de 85 ans. "
                     "Enseignante pendant plus de trente ans, elle laisse le souvenir d'une femme curieuse, généreuse et "
                     "toujours prête à mettre un couvert de plus.</p><p>La famille vous accueillera au salon "
                     "Les Trois-Saules.</p>"}))
if marguerite:
    step('family', lambda: (
        member(marguerite, '', '', 'child', partner_id=family_user.partner_id.id, portal_role='manager'),
        member(marguerite, 'Robert', 'Tremblay', 'spouse'), member(marguerite, 'Étienne', 'Tremblay', 'child'),
        member(marguerite, 'Camille', 'Roy', 'grandchild')))
    step('contract Marguerite', lambda: contract(marguerite, family_user.partner_id, 'Crémation avec exposition'))
    step('bookings Marguerite', lambda: (
        booking(marguerite, 'Exposition', 'visitation', at(2, 10), at(2, 14), rooms['Salon Érable']),
        booking(marguerite, 'Cérémonie', 'funeral', at(2, 14, 30), at(2, 15, 30), rooms['Salon Érable'])))
    for author, relation, text, state in (
            ('Denise Lapointe', 'friend', "Marguerite avait le don de rendre chaque visite spéciale. Mes pensées sont avec vous.", 'published'),
            ('Jean-Pierre Caron', 'student', "Elle m'a donné le goût de lire en troisième année. Merci, Madame Tremblay.", 'published'),
            ('Famille Bergeron', 'neighbor', "Nos plus sincères condoléances à toute la famille.", 'draft')):
        step('condolence ' + author, lambda author=author, relation=relation, text=text, state=state: one(
            'ofunero.condolence', [('case_id', '=', marguerite.id), ('author_name', '=', author)],
            {'case_id': marguerite.id, 'author_name': author, 'author_email': 'visiteur@exemple.test',
             'relation': relation, 'message': text, 'state': state}))

# 2. Burial being arranged, contract still a quotation
roland = step('case Roland', lambda: case('Roland', 'Fournier', {
    'stage': 'arrangements', 'birth_date': '1936-11-02', 'death_date': today - timedelta(days=2), 'birth_place': 'Magog',
    'disposition_type': 'burial', 'exposition_kind': 'body', 'ceremony_kind': 'religious', 'embalming': 'yes',
    'cemetery_id': cemetery.id, 'meeting_date': today + timedelta(days=1)}))
if roland:
    step('family Roland', lambda: member(roland, 'Monique', 'Fournier', 'spouse'))
    step('quotation Roland', lambda: contract(roland, person('Luc Fournier', 'luc@exemple.test'), 'Inhumation traditionnelle', False))
    step('bookings Roland', lambda: (
        booking(roland, 'Exposition', 'visitation', at(5, 13), at(5, 20), rooms['Salon Saule']),
        booking(roland, "Funérailles à l'église", 'funeral', at(6, 11), at(6, 12), None, church),
        booking(roland, 'Inhumation', 'burial', at(6, 13), at(6, 14), None, cemetery)))

# 3. First call: transfer to do
yvette = step('case Yvette', lambda: case('Yvette', 'Beaulieu', {
    'stage': 'first_call', 'birth_date': '1948-08-23', 'death_date': today, 'birth_place': 'Granby'}))
if yvette:
    step('transfer Yvette', lambda: booking(yvette, "Transfert depuis l'hôpital", 'transfer', at(1, 9), at(1, 10, 30), None, hospital))

# 4. Closed case with an online notice
step('case Armand', lambda: case('Armand', 'Desrochers', {
    'stage': 'closed', 'birth_date': '1939-01-30', 'death_date': today - timedelta(days=40), 'birth_place': 'Drummondville',
    'disposition_type': 'cremation', 'obituary_published': True,
    'obituary_html': "<p>Menuisier de métier et jardinier dans l'âme, Armand Desrochers nous a quittés à l'âge de 87 ans. "
                     "Il laisse dans le deuil ses enfants, ses petits-enfants et ses nombreux amis.</p>"}))

# 5. Prearrangements: one signed, one to finish
gisele = step('case Gisèle', lambda: case('Gisèle', 'Pomerleau', {
    'case_type': 'prearrangement', 'stage': 'prearrangement', 'birth_date': '1950-06-12',
    'prearrangement_date': today - timedelta(days=60), 'disposition_type': 'cremation'}))
if gisele:
    step('contract Gisèle', lambda: contract(gisele, gisele.partner_id, 'Crémation directe'))
bernard = step('case Bernard', lambda: case('Bernard', 'Lemieux', {
    'case_type': 'prearrangement', 'stage': 'prearrangement', 'birth_date': '1946-02-08',
    'prearrangement_date': today, 'disposition_type': 'burial'}))
if bernard:
    step('quotation Bernard', lambda: contract(bernard, bernard.partner_id, 'Inhumation traditionnelle', False))
step('screen token', lambda: [room.action_generate_screen_token() for room in rooms.values() if room and not room.screen_token])
env.cr.commit()
print('SEED done: cases', env['ofunero.funeral.case'].search_count([]), 'orders', env['sale.order'].search_count([]))
