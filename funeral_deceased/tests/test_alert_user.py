from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestAlertUser(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.advisor = new_test_user(cls.env, login='alert_advisor', groups='base.group_user')
        cls.seller = new_test_user(cls.env, login='alert_seller', groups='sales_team.group_sale_salesman')
        cls.portal = new_test_user(cls.env, login='alert_portal', groups='base.group_portal')

    def _case(self, user, seller=None):
        partner = self.env['res.partner'].create({'name': 'Défunt alerte'})  # one case per deceased
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id, 'user_id': user.id})
        if seller:
            self.env['sale.order'].create({'partner_id': partner.id, 'case_id': case.id, 'user_id': seller.id})
        return case

    def test_advisor_first(self):
        self.assertEqual(self._case(self.advisor, self.seller)._get_alert_user(), self.advisor)

    def test_seller_when_no_internal_advisor(self):
        self.assertEqual(self._case(self.portal, self.seller)._get_alert_user(), self.seller)
        system = self.env.ref('base.user_root')  # OdooBot: archived, never receives an alert
        self.assertEqual(self._case(system, self.seller)._get_alert_user(), self.seller)

    def test_fallbacks_then_admin(self):
        case = self._case(self.portal)
        self.assertEqual(case._get_alert_user(self.portal, self.advisor), self.advisor)
        self.assertEqual(case._get_alert_user(), self.env.ref('base.user_admin'))
        self.assertEqual(self.env['ofunero.funeral.case']._get_alert_user(self.seller), self.seller)
