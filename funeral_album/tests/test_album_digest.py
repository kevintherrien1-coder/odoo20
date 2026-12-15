from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tools.binary import BinaryBytes

from odoo.addons.base.tests.common import BaseCommon
from odoo.addons.funeral_portal.tests.common import FamilyCommon

from .common import picture


@tagged('post_install', '-at_install')
class TestAlbumDigest(FamilyCommon, BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'base.group_erp_manager',
                        'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.anne, cls.anne_member = cls._create_portal_relative('anne', 'contributor')
        cls.luc, cls.luc_member = cls._create_portal_relative('luc', 'reader')

    def test_new_photos_of_others_are_announced(self):
        since = fields.Datetime.now() - timedelta(hours=1)
        self.env['ofunero.album.photo'].create({
            'case_id': self.deceased.id,
            'uploaded_by_id': self.anne.partner_id.id,
            'image_1920': BinaryBytes(picture()),
        })
        self.assertIn('Nouvelles photos dans l\'album : 1', self.luc_member._get_digest_news(since))
        self.assertFalse(self.anne_member._get_digest_news(since))
