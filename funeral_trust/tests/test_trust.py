from datetime import date, timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged
from odoo.tools import BinaryBytes

from odoo.addons.funeral_prearrangement.tests.common import PrearrangementCommon


@tagged('post_install', '-at_install')
class TestFuneralTrust(PrearrangementCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.trust_retention_rate = 10.0
        cls.depositary = cls.env['ofunero.trust.depositary'].create({
            'name': 'Caisse test', 'account_number': '123-45', 'engagement_date': '2026-01-05'})
        cls.env.company.trust_depositary_id = cls.depositary
        cls.today = fields.Date.context_today(cls.env['ofunero.trust.account'])

    def _contract(self, off_premises=False):
        order = self.env['ofunero.funeral.case']._create_prearrangement_request(
            self.template, self.env['sale.order.template.line'], self.beneficiary_vals, None, '')
        order.concluded_off_premises = off_premises
        order.registry_consulted_date = self.today
        order.action_confirm()
        return order.trust_account_ids

    def _attachment(self, name='preuve.pdf'):
        return self.env['ir.attachment'].create({'name': name, 'raw': b'%PDF-1.4 test'})

    def _deposit_all(self):
        batch = self.env['ofunero.trust.batch']._create_deposit_batch(self.depositary)
        batch.action_send()
        batch.action_confirm()
        return batch

    def _withdraw_all(self):
        batch = self.env['ofunero.trust.batch']._create_withdrawal_batch(self.depositary)
        batch.action_send()
        batch.action_confirm()
        return batch

    def test_contract_trust_amount_follows_company_rate(self):
        order = self._contract().order_id
        self.assertAlmostEqual(order.amount_trust, 1575)  # 90 % of 1 750, disbursements included
        self.env.company.trust_retention_rate = 0.0
        order.invalidate_recordset(['amount_trust'])
        self.assertAlmostEqual(order.amount_trust, 1750)
        with self.assertRaises(Exception):
            self.env.company.trust_retention_rate = 15.0

    def test_confirm_opens_register(self):
        account = self._contract()
        self.assertEqual(len(account), 1)
        self.assertEqual(account.state, 'active')
        self.assertEqual(account.contract_total, 1750)
        self.assertEqual(account.depositary_id, self.depositary)
        self.assertEqual(account.registry_fee, 30)
        self.assertEqual(account.registry_due_date, account.conclusion_date + timedelta(days=45))
        self.assertEqual(account.copy_due_date, account.conclusion_date + timedelta(days=10))

    def test_collection_and_deposit(self):
        account = self._contract()
        account._record_collection(1000, self.today)
        self.assertEqual(account.amount_collected, 1000)
        self.assertEqual(account.amount_to_deposit, 900)
        self.assertEqual(account.next_deposit_due, self.today + timedelta(days=45))
        self.assertFalse(account.deposit_late)
        batch = self._deposit_all()
        self.assertEqual(batch.amount_total, 900)
        self.assertEqual(account.amount_to_deposit, 0)
        self.assertEqual(account.balance_principal, 900)
        self.assertEqual(account.first_deposit_date, batch.date)
        self.assertEqual(batch._get_first_deposit_accounts(), account)  # language given at the first deposit
        self.assertEqual(account.amount_remaining, 750)

    def test_late_deposit_and_engagement_required(self):
        account = self._contract()
        account._record_collection(500, self.today - timedelta(days=50))
        self.assertTrue(account.deposit_late)
        self.depositary.engagement_date = False
        batch = self.env['ofunero.trust.batch']._create_deposit_batch(self.depositary)
        with self.assertRaises(UserError):
            batch.action_confirm()

    def test_cooling_off_blocks_payment(self):
        account = self._contract(off_premises=True)
        self.assertEqual(account.state, 'cooling_off')
        self.assertEqual(account.cooling_off_end, account.conclusion_date + timedelta(days=30))
        with self.assertRaises(UserError):
            account._record_collection(100, self.today)
        account.copy_received_date = self.today - timedelta(days=31)
        account._check_cooling_off_state()
        self.assertEqual(account.state, 'active')
        account._record_collection(100, self.today)
        self.assertEqual(account.amount_collected, 100)

    def test_free_resolution_during_cooling_off(self):
        account = self._contract(off_premises=True)
        account._resolve(self.today, 'buyer', attachments=self._attachment())
        self.assertEqual(account.state, 'resolved')
        self.assertEqual(account.resolution_type, 'free')
        self.assertEqual(account.refund_amount, 0)
        self.assertTrue(account.refund_paid_date)
        self.assertEqual(account.registry_update_due, self.today + timedelta(days=45))

    def test_resolution_with_penalty(self):
        account = self._contract()
        account._record_collection(1750, self.today)
        self._deposit_all()
        values = account._get_resolution_values(self.today)
        self.assertEqual(values['resolution_type'], 'penalty')
        self.assertAlmostEqual(values['refund_amount'], 1575)
        self.assertAlmostEqual(values['retained_by_seller'], 175)
        account._resolve(self.today, 'buyer', attachments=self._attachment())
        self.assertEqual(account.refund_due_date, self.today + timedelta(days=45))
        batch = self.env['ofunero.trust.batch']._create_withdrawal_batch(self.depositary)
        with self.assertRaises(UserError):
            batch.action_confirm()  # no receipt of the refund yet
        with self.assertRaises(UserError):
            account.action_mark_refund_paid()
        account.refund_receipt = BinaryBytes(b'%PDF-1.4 recu')
        account.action_mark_refund_paid()
        self.assertEqual(account.amount_refunded, 1575)
        batch.action_confirm()
        self.assertEqual(account.balance_total, 0)
        account.action_close()
        self.assertEqual(account.state, 'closed')

    def test_resolution_counts_sums_not_yet_deposited(self):
        account = self._contract()
        account._record_collection(1000, self.today)
        values = account._get_resolution_values(self.today)
        self.assertAlmostEqual(values['refund_amount'], 900)
        self.assertAlmostEqual(values['retained_by_seller'], 100)

    def test_trust_user_deletes_nothing(self):
        user = new_test_user(self.env, login='trust_user_delete', groups='funeral_trust.group_trust_user')
        account = self._contract()
        Wizard = self.env['ofunero.trust.installment.wizard'].with_user(user).with_context(
            default_account_id=account.id)
        first = self.today + timedelta(days=60)
        Wizard.create({'count': 2, 'interval': 'month', 'first_date': first}).action_confirm()
        # A new schedule still replaces the previous one.
        Wizard.create({'count': 3, 'interval': 'month', 'first_date': first}).action_confirm()
        self.assertEqual(len(account.installment_ids), 3)
        with self.assertRaises(AccessError):
            account.installment_ids[:1].with_user(user).unlink()
        account._record_collection(100, self.today)
        self.assertTrue(account.movement_ids)
        with self.assertRaises(AccessError):
            account.movement_ids.with_user(user).unlink()

    def test_installments_and_default(self):
        account = self._contract()
        wizard = self.env['ofunero.trust.installment.wizard'].with_context(default_account_id=account.id).create({
            'count': 4, 'interval': 'month', 'first_date': self.today - timedelta(days=120)})
        wizard.action_confirm()
        self.assertEqual(len(account.installment_ids), 4)
        self.assertAlmostEqual(sum(account.installment_ids.mapped('amount')), 1750)
        account._record_collection(437.5, self.today - timedelta(days=119))
        self.assertEqual(account.installment_ids[0].state, 'paid')
        self.assertEqual(account.installment_ids[1].state, 'late')
        self.env.company.trust_default_days = 30
        account._check_payment_default()
        self.assertEqual(account.state, 'default')
        account._record_collection(1312.5, self.today)
        self.assertEqual(account.state, 'active')

    def test_furnished_before_first_deposit_reduces_deposit(self):
        account = self._contract()
        account._record_collection(1000, self.today)
        account._record_furnished('Urne test', 550, self.today, 'possession', self._attachment())
        self.assertAlmostEqual(account.amount_to_deposit, 350)
        self.assertEqual(account.furnished_amount, 550)

    def test_furnished_after_deposit_withdraws(self):
        account = self._contract()
        account._record_collection(1750, self.today)
        self._deposit_all()
        furnished = account._record_furnished('Urne test', 550, self.today, 'reserved', self._attachment())
        self.assertEqual(furnished.movement_id.amount, 550)
        self.assertEqual(furnished.movement_id.withdrawal_reason, 'furnished')
        self._withdraw_all()
        self.assertAlmostEqual(account.balance_principal, 1025)

    def test_modification_lowering_price(self):
        account = self._contract()
        account._record_collection(1750, self.today)
        self._deposit_all()
        refund = account._modify(1500, self.today, self._attachment())
        self.assertEqual(refund, 250)
        self.assertEqual(account.contract_total, 1500)
        self.assertEqual(account.amount_refunded, 250)
        withdrawal = account.movement_ids.filtered(lambda move: move.withdrawal_reason == 'modification')
        self.assertEqual(withdrawal.amount, 250)

    def test_execution_at_death(self):
        account = self._contract()
        account._record_collection(1000, self.today)
        self._deposit_all()
        with self.assertRaises(UserError):
            account._execute(self.today, '', 'sworn', 'Funérailles', 900)
        account._execute(self.today, 'A-123', 'liquidator', 'Funérailles', 900,
                         signer='Luc Prévoyant', attachments=self._attachment())
        self.assertEqual(account.state, 'executed')
        self.assertEqual(account.estate_balance, 750)
        self._withdraw_all()
        self.assertEqual(account.balance_total, 0)
        # A payment of the estate after the death is not deposited (art. 21, 2°).
        account._record_collection(750, self.today)
        self.assertEqual(account.amount_to_deposit, 0)

    def test_yearly_revenue_and_release(self):
        account = self._contract()
        account._record_collection(1000, date(2025, 1, 1))
        batch = self.env['ofunero.trust.batch']._create_deposit_batch(self.depositary)
        batch.date = date(2025, 1, 1)
        batch.action_send()
        batch.action_confirm()
        revenue = self.env['ofunero.trust.revenue'].create({
            'depositary_id': self.depositary.id, 'year': 2025,
            'cpi_previous': 160.0, 'cpi_current': 163.6, 'revenue_earned': 40.0,
            'calculation_date': date(2026, 3, 20)})
        self.assertAlmostEqual(revenue.rate, 2.25)
        revenue.action_compute()
        self.assertAlmostEqual(revenue.average_balance, 900, delta=0.01)
        self.assertAlmostEqual(revenue.amount_retained, 20.25)
        self.assertAlmostEqual(revenue.amount_seller, 19.75)
        revenue.action_confirm()
        self.assertAlmostEqual(account.balance_revenue, 20.25)
        self.assertAlmostEqual(account._get_revenue_release(450), 10.13, delta=0.01)
        values = account._get_resolution_values(self.today)
        self.assertAlmostEqual(values['refund_amount'], 920.25)

    def test_depositary_change(self):
        account = self._contract()
        new = self.env['ofunero.trust.depositary'].create({'name': 'Banque test'})
        wizard = self.env['ofunero.trust.depositary.change.wizard'].create({
            'depositary_id': self.depositary.id, 'new_depositary_id': new.id})
        with self.assertRaises(UserError):
            wizard.action_confirm()
        new.engagement_date = self.today
        wizard.action_confirm()
        self.assertEqual(account.depositary_id, new)
        self.assertEqual(self.env.company.trust_depositary_id, new)

    def test_cron_schedules_deadlines(self):
        account = self._contract()
        account._record_collection(1000, self.today - timedelta(days=40))
        self.env['ofunero.trust.account']._cron_check_deadlines()
        summaries = account.activity_ids.mapped('summary')
        self.assertNotIn("Déposer en fidéicommis", summaries, "one reminder per depositary, not per contract")
        self.assertIn("Inscrire le contrat au registre", summaries)
        self.assertIn("Transmettre la copie au tiers désigné", summaries)

    def test_one_deposit_reminder_per_depositary(self):
        manager = new_test_user(self.env, login='trust_manager', groups='funeral_trust.group_trust_manager')
        self.env.company.trust_manager_id = manager
        first, second = self._contract(), self._contract()
        first._record_collection(1000, self.today - timedelta(days=40))
        second._record_collection(500, self.today - timedelta(days=38))
        Account = self.env['ofunero.trust.account']
        Account._cron_check_deadlines()
        Account._cron_check_deadlines()  # idempotent
        reminder = self.depositary.activity_ids.filtered(lambda act: act.summary == "Bordereau de dépôt à préparer")
        self.assertEqual(len(reminder), 1)
        self.assertEqual(reminder.user_id, manager)
        self.assertEqual(reminder.date_deadline, self.today + timedelta(days=5))
        self.assertIn("2 contrat(s)", str(reminder.note))
        self.assertIn(self.depositary.currency_id.format(1350).replace('\xa0', '&nbsp;'), str(reminder.note))
        self.depositary.action_create_deposit_batch()
        self.assertFalse(self.depositary.activity_ids.filtered(lambda act: act.summary == "Bordereau de dépôt à préparer"))

    def test_money_reminders_go_to_trust_manager(self):
        manager = new_test_user(self.env, login='trust_manager2', groups='funeral_trust.group_trust_manager')
        account = self._contract()
        account._schedule_deadline("Rappel papier", self.today)
        account._schedule_deadline("Rappel argent", self.today, money=True)
        advisor = account.case_id._get_alert_user()
        by_summary = {act.summary: act.user_id for act in account.activity_ids}
        self.assertEqual(by_summary["Rappel argent"], advisor, "no manager set: the advisor")
        self.env.company.trust_manager_id = manager
        account._schedule_deadline("Autre rappel argent", self.today, money=True)
        account._schedule_deadline("Autre rappel papier", self.today)
        by_summary = {act.summary: act.user_id for act in account.activity_ids}
        self.assertEqual(by_summary["Autre rappel argent"], manager)
        self.assertEqual(by_summary["Autre rappel papier"], advisor)

    def test_payment_records_collection(self):
        journal = self.env['account.journal'].search(
            [('type', '=', 'bank'), ('company_id', '=', self.env.company.id)], limit=1)
        if not journal:
            self.skipTest("Aucun journal de banque dans la base.")
        account = self._contract(off_premises=True)
        wizard = self.env['ofunero.trust.collection.wizard'].create({
            'account_id': account.id, 'amount': 500, 'journal_id': journal.id})
        with self.assertRaises(UserError):
            wizard.action_confirm()  # cooling-off period (art. 12)
        account.copy_received_date = self.today - timedelta(days=31)
        account._check_cooling_off_state()
        wizard.action_confirm()
        payment = account.movement_ids.payment_id
        self.assertEqual(payment.amount, 500)
        self.assertEqual(payment.trust_account_id, account)
        self.assertEqual(account.amount_to_deposit, 450)
        # An invoicing user (trust user, who cannot delete movements) resets the payment.
        accountant = new_test_user(self.env, login='trust_accountant', groups='account.group_account_invoice')
        payment.with_user(accountant).action_draft()
        self.assertEqual(account.amount_collected, 0)
