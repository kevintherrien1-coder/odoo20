from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _get_translation_frontend_modules_name(cls):
        # The photo editor is used on the portal: its translations too.
        return super()._get_translation_frontend_modules_name() + ['partner_image_editor']
