from odoo import fields, http
from odoo.http import request

from odoo.addons.funeral_contract_sign.controllers.contract import FuneralContractPortal
from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr


class OnlineRequestPortal(FuneralContractPortal):

    def _prepare_portal_counter_values(self, counter):
        if counter == 'funeral_request_count':
            Case = request.env['ofunero.funeral.case']
            return Case._name, Case._get_online_request_domain(request.env.user.partner_id), 'sudo'
        return super()._prepare_portal_counter_values(counter)

    def _keeps_portal_home(self):
        # A relative who also asked online follows the request from the home.
        return bool(self._get_request_cases()) or super()._keeps_portal_home()

    def _get_request_cases(self):
        Case = request.env['ofunero.funeral.case']
        # sudo: limited to the cases where the visitor's own contact asks or buys.
        return Case.sudo().search(
            Case._get_online_request_domain(request.env.user.partner_id), order='create_date desc, id desc')

    def _get_request_contract(self, case, partner):
        """The pre-arrangement contract of ``case`` the visitor buys: the last one
        not cancelled, else the last one."""
        orders = case.sale_order_ids.filtered(
            lambda order: order.is_prearrangement and order.partner_id == partner).sorted('id', reverse=True)
        return orders.filtered(lambda order: order.state != 'cancel')[:1] or orders[:1]

    def _prepare_request_status(self, case, order):
        """(step, label, detail) of a request, in words for the family."""
        today = fields.Date.context_today(case)
        sign_state = order.contract_sign_state if order else 'seller'
        advisor = case._get_alert_user().name or ''
        if sign_state == 'seller':
            if case.case_type == 'at_need':
                return 'received', request.env._("Demande reçue"), request.env._(
                    "Nous vous rappelons au plus vite. Pour une urgence, téléphonez-nous.")
            return 'received', request.env._("Demande reçue"), request.env._(
                "%s vous contactera pour revoir votre demande avec vous. Rien n'est payé.", advisor)
        if sign_state == 'buyer':
            return 'to_sign', request.env._("Votre contrat est prêt à signer"), request.env._(
                "Lisez-le à votre rythme. Vous pouvez demander une correction avant de signer.")
        if sign_state == 'paper':
            return 'paper', request.env._("Contrat sur papier"), request.env._(
                "Vous avez choisi le papier : le salon vous le remettra pour signature.")
        if sign_state == 'refused':
            return 'closed', request.env._("Demande fermée"), request.env._("Ce contrat n'a pas été signé.")
        if sign_state == 'resolved':
            return 'closed', request.env._("Contrat annulé"), request.env._(
                "Vous avez mis fin à ce contrat le %s.", format_date_fr(order.resolution_notice_date.date()))
        free_until = order.cancellation_free_until
        if free_until and free_until >= today:
            return 'signed', request.env._("Contrat signé"), request.env._(
                "Vous pouvez l'annuler sans frais jusqu'au %s. Aucun paiement ne vous sera demandé avant.",
                format_date_fr(free_until))
        return 'active', request.env._("Contrat en vigueur"), ''

    def _prepare_request_values(self, case):
        partner = request.env.user.partner_id
        order = self._get_request_contract(case, partner)
        step, label, detail = self._prepare_request_status(case, order)
        values = {
            'id': case.id,
            'person': case.partner_id.name or '',
            'is_for_me': case.partner_id == partner,
            'title': (
                order.sale_order_template_id.name if order and order.sale_order_template_id
                else request.env._("Préarrangement") if case.case_type == 'prearrangement'
                else request.env._("Soumission")),
            'date': format_date_fr(fields.Date.context_today(case, case.online_request_date or case.create_date)),
            'step': step,
            'label': label,
            'detail': detail,
            'contract_url': '',
            'contract_label': '',
            'total': '',
            'paid': '',
            'next_installment': '',
        }
        if order and step in ('to_sign', 'signed', 'active', 'closed', 'paper'):
            values['contract_url'] = self._get_contract_url(order)
            values['contract_label'] = (
                request.env._("Lire et signer mon contrat") if step == 'to_sign'
                else request.env._("Voir mon contrat"))
        if order:
            values['total'] = self._format_amount(order, order.amount_total)
        account = order.trust_account_ids[:1] if order else None
        if account and step == 'active':
            values['paid'] = self._format_amount(order, account.amount_collected)
            installment = account.installment_ids.filtered(
                lambda line: line.amount_paid < line.amount).sorted('date_due')[:1]
            if installment:
                values['next_installment'] = request.env._(
                    "Prochain versement : %(amount)s le %(date)s",
                    amount=self._format_amount(order, installment.amount - installment.amount_paid),
                    date=format_date_fr(installment.date_due))
        return values

    @http.route('/my/demandes', type='http', auth='user', website=True, sitemap=False)
    def online_requests(self, **kwargs):
        values = self._prepare_family_layout_values()
        values.update({
            'page_name': 'funeral_requests',
            'requests': [self._prepare_request_values(case) for case in self._get_request_cases()],
            'funeral_home': self._get_funeral_home_values(),
        })
        return request.render('funeral_online_request.portal_online_requests', values)
