"""Fictitious records and test accounts to try the funeral modules locally.

Run with the Odoo shell, on a development database only:

    powershell -File dev/odoo.ps1 shell dev/seed_demo.py

Run by hand, set PYTHONUTF8=1 first: on Windows Python otherwise reads stdin as
cp1252 and every accent is stored garbled ("Démo" becomes "DÃ©mo").

Everything it creates is named "[TEST]". The passwords of the two accounts are
generated into dev/demo-credentials.local.env, which git ignores. With the
environment variable SEED_DEMO=remove, the accounts are archived and the screen
of the test room is disabled: do it before using the database for real.
"""

import io
import os
import secrets
from datetime import timedelta
from pathlib import Path

from PIL import Image, ImageDraw

from odoo import Command, fields
from odoo.tools.binary import BinaryBytes

if len('é') != 1:
    raise SystemExit("seed_demo.py was read as cp1252, not UTF-8: set PYTHONUTF8=1 "
                     "or run it with dev/odoo.ps1 shell dev/seed_demo.py")

CREDENTIALS = Path(os.environ.get('SEED_DEMO_CREDENTIALS', 'dev/demo-credentials.local.env'))
STAFF_LOGIN = 'test.salon@example.test'
FAMILY_LOGIN = 'test.famille@example.test'


def passwords():
    if CREDENTIALS.exists():
        return dict(line.split('=', 1) for line in CREDENTIALS.read_text().splitlines() if '=' in line)
    values = {'STAFF_PASSWORD': secrets.token_urlsafe(16), 'FAMILY_PASSWORD': secrets.token_urlsafe(16)}
    CREDENTIALS.write_text(''.join('%s=%s\n' % item for item in values.items()))
    return values


def picture(color, label, size=(1200, 800)):
    image = Image.new('RGB', size, color)
    ImageDraw.Draw(image).text((40, 40), label, fill='white')
    output = io.BytesIO()
    image.save(output, 'JPEG')
    return BinaryBytes(output.getvalue())


def one(model, domain, values):
    record = env[model].with_context(active_test=False).search(domain, limit=1)  # noqa: F821
    return record or env[model].create(values)  # noqa: F821


def user(login, name, password, groups):
    record = env['res.users'].with_context(active_test=False).search([('login', '=', login)])  # noqa: F821
    values = {'password': password, 'active': True,
              'group_ids': [Command.link(env.ref(group).id) for group in groups]}  # noqa: F821
    if not record:
        record = env['res.users'].with_context(no_reset_password=True).create({  # noqa: F821
            'name': name, 'login': login, 'email': login, 'lang': 'fr_CA' if env.ref(  # noqa: F821
                'base.lang_fr_CA', raise_if_not_found=False) else False,
            'group_ids': [Command.set([env.ref(group).id for group in groups])],  # noqa: F821
        })
    record.write(values)
    return record


def seed():
    keys = passwords()
    deceased = one('ofunero.funeral.case', [('partner_id.name', '=', '[TEST] Jeanne Démo')], {
        'first_name': '[TEST] Jeanne', 'last_name': 'Démo', 'stage': 'service', 'obituary_published': True,
        'birth_date': '1942-03-04', 'death_date': '2026-11-20', 'birth_place': 'Alma',
        'obituary_html': '<p>Avis fictif pour les essais.</p>',
        'image_1920': picture('#7A5C2E', 'Portrait', (600, 720)),
    })
    user(STAFF_LOGIN, '[TEST] Employé du salon', keys['STAFF_PASSWORD'],
         ['base.group_user', 'base.group_partner_manager', 'project.group_project_user',
          'sales_team.group_sale_salesman_all_leads', 'ofunero_roles.group_advisor'])
    family = user(FAMILY_LOGIN, '[TEST] Responsable famille', keys['FAMILY_PASSWORD'], ['base.group_portal'])
    one('ofunero.family.member',
        [('case_id', '=', deceased.id), ('partner_id', '=', family.partner_id.id)],
        {'case_id': deceased.id, 'partner_id': family.partner_id.id, 'relation': 'child',
         'portal_role': 'manager', 'in_obituary': False})
    location = one('res.partner', [('name', '=', '[TEST] Salon des essais')], {
        'name': '[TEST] Salon des essais', 'is_company': True, 'is_funeral_location': True,
        'funeral_location_type': 'funeral_home',
    })
    room = one('ofunero.room', [('name', '=', '[TEST] Salle Érable')],
               {'name': '[TEST] Salle Érable', 'location_id': location.id})
    room.active = True
    now = fields.Datetime.now()
    booking = env['ofunero.room.booking'].search(  # noqa: F821
        [('room_id', '=', room.id), ('date_end', '>', now), ('state', '=', 'confirmed')], limit=1)
    if not booking:
        booking = env['ofunero.room.booking'].create({  # noqa: F821
            'name': '[TEST] Exposition', 'room_id': room.id, 'case_id': deceased.id,
            'event_type': 'funeral', 'date_start': now - timedelta(minutes=10),
            'date_end': now + timedelta(hours=3),
        })
    if not deceased.album_photo_ids:
        for color, caption, public in (
            ('#2F3E3A', 'Au chalet', True), ('#7A5C2E', 'Le mariage', False), ('#5B655F', 'En famille', False),
        ):
            env['ofunero.album.photo'].create({  # noqa: F821
                'case_id': deceased.id, 'caption': caption, 'show_on_obituary': public,
                'image_1920': picture(color, caption),
            })
    if not deceased.family_member_ids.filtered(lambda member: not member.partner_id):
        for first_name, relation in (('Paul', 'spouse'), ('Léa', 'grandchild')):
            env['ofunero.family.member'].create({  # noqa: F821
                'case_id': deceased.id, 'first_name': first_name, 'last_name': 'Démo',
                'relation': relation,
            })
    one('ofunero.condolence', [('case_id', '=', deceased.id)], {
        'case_id': deceased.id, 'author_name': 'Voisine fictive', 'author_email': 'voisine@example.test',
        'message': 'Message fictif de sympathie.', 'state': 'published',
    })
    if not env['sale.order'].search([('funeral_booking_id', '=', booking.id)], limit=1):  # noqa: F821
        florist = one('res.partner', [('name', '=', '[TEST] Fleuriste')],
                      {'name': '[TEST] Fleuriste', 'email': 'fleuriste@example.test'})
        template = one('product.template', [('name', '=', '[TEST] Gerbe')], {
            'name': '[TEST] Gerbe', 'type': 'consu', 'list_price': 80, 'is_published': False,
            'is_funeral_flower': True, 'seller_ids': [Command.create({'partner_id': florist.id, 'price': 40})],
        })
        buyer = one('res.partner', [('name', '=', '[TEST] Acheteur')], {'name': '[TEST] Acheteur'})
        order = env['sale.order'].create({  # noqa: F821
            'partner_id': buyer.id, 'funeral_booking_id': booking.id, 'funeral_sender': 'La famille Démo',
            'funeral_card_message': 'Avec toute notre affection.',
            'order_line': [Command.create({'product_id': template.product_variant_id.id})],
        })
        # Shown to the family only: no purchase is sent for this test order.
        order.write({'state': 'sale', 'date_order': now})
    if not room.screen_token:
        room.action_generate_screen_token()
    custom_items()
    env.cr.commit()  # noqa: F821
    print('SEED deceased=%s room=%s booking=%s' % (deceased.id, room.id, booking.id))
    print('SEED screen address: on the form of the test room')


def custom_items():
    """Made-to-measure demo items bought per contract (funeral_stock only)."""
    if not env['ir.module.module'].search([('name', '=', 'funeral_stock'), ('state', '=', 'installed')]):  # noqa: F821
        return
    mto = env.ref('stock.route_warehouse0_mto')  # noqa: F821
    mto.active = True  # as funeral_stock's post_init_hook does
    supplier = one('res.partner', [('name', '=', '[TEST] Fournisseur funéraire')],
                   {'name': '[TEST] Fournisseur funéraire', 'is_company': True,
                    'email': 'fournisseur@example.test'})
    for name in ('Urne en érable', 'Signets commémoratifs (100)'):
        template = env['product.template'].search([('name', '=', name)], limit=1)  # noqa: F821
        if not template:
            continue
        values = {'route_ids': [Command.link(mto.id)]}
        if supplier not in template.seller_ids.partner_id:
            values['seller_ids'] = [Command.create({
                'partner_id': supplier.id, 'price': round(template.list_price * 0.5, 2)})]
        template.write(values)


def remove():
    users = env['res.users'].search([('login', 'in', [STAFF_LOGIN, FAMILY_LOGIN])])  # noqa: F821
    users.write({'active': False})
    rooms = env['ofunero.room'].search([('name', '=', '[TEST] Salle Érable')])  # noqa: F821
    rooms.write({'screen_token': False})
    env['ofunero.room.booking'].search([('room_id', 'in', rooms.ids)]).write({'state': 'cancelled'})  # noqa: F821
    deceased = env['ofunero.funeral.case'].search([('partner_id.name', '=', '[TEST] Jeanne Démo')])  # noqa: F821
    deceased.obituary_published = False
    env.cr.commit()  # noqa: F821
    print('SEED removed: %s accounts archived, screen disabled' % len(users))


remove() if os.environ.get('SEED_DEMO') == 'remove' else seed()
