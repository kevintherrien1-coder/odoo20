import json

from markupsafe import Markup

from odoo import SUPERUSER_ID, api
from odoo.tools import sql


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _migrate_photo(env)
    _migrate_obituary(env)


def _migrate_photo(env):
    """The memorial photo moves from the removed `photo` field to the
    partner image (image_1920), which also generates the smaller sizes."""
    env.cr.execute("""
        SELECT id, res_id
          FROM ir_attachment
         WHERE res_model = 'res.partner'
           AND res_field = 'photo'
           AND res_id IS NOT NULL
    """)
    rows = env.cr.fetchall()
    if not rows:
        return
    attachments = env['ir.attachment'].browse([attachment_id for attachment_id, _res_id in rows])
    for attachment, (_attachment_id, partner_id) in zip(attachments, rows):
        env['res.partner'].browse(partner_id).image_1920 = attachment.raw
    attachments.unlink()


def _migrate_obituary(env):
    """The plain text `obituary` becomes the sanitized `obituary_html`:
    each line becomes a paragraph, in every language."""
    if not sql.column_exists(env.cr, 'res_partner', 'obituary'):
        return
    env.cr.execute("SELECT id, obituary FROM res_partner WHERE obituary IS NOT NULL")
    for partner_id, translations in env.cr.fetchall():
        html = {lang: _text_to_html(text) for lang, text in translations.items()}
        env.cr.execute(
            "UPDATE res_partner SET obituary_html = %s, has_obituary = TRUE WHERE id = %s",
            [json.dumps(html), partner_id],
        )
    env.cr.execute("ALTER TABLE res_partner DROP COLUMN obituary")


def _text_to_html(text):
    lines = [line.strip() for line in (text or '').splitlines() if line.strip()]
    return str(Markup().join(Markup('<p>%s</p>') % line for line in lines))
