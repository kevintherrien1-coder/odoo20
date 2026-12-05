from odoo.fields import Command
from odoo.tests import TransactionCase


class PrearrangementCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tax = cls.env['account.tax'].create({
            'name': 'Test 10 %', 'amount': 10, 'amount_type': 'percent', 'type_tax_use': 'sale'})
        Product = cls.env['product.product']

        def product(name, price, item_type, taxed=True):
            return Product.create({
                'name': name, 'list_price': price, 'type': 'service',
                'funeral_item_type': item_type,
                'taxes_id': [Command.set(cls.tax.ids if taxed else [])],
            })

        cls.service = product('Transfert test', 1000, 'service')
        cls.good = product('Urne test', 500, 'good')
        cls.disbursement = product('Acte test', 100, 'disbursement', taxed=False)
        cls.option = product('Vidéo test', 200, 'service')
        cls.template = cls.env['sale.order.template'].create({
            'name': 'Forfait test',
            'is_prearrangement_offer': True,
            'sale_order_template_line_ids': [
                Command.create({'display_type': 'line_section', 'name': 'Inclus', 'sequence': 1}),
                Command.create({'product_id': cls.service.id, 'sequence': 2}),
                Command.create({'product_id': cls.good.id, 'sequence': 3}),
                Command.create({'product_id': cls.disbursement.id, 'sequence': 4}),
                Command.create({'display_type': 'line_section', 'name': 'Options', 'sequence': 5,
                                'is_optional': True}),
                Command.create({'product_id': cls.option.id, 'sequence': 6}),
            ],
        })
        cls.option_line = cls.template.sale_order_template_line_ids.filtered(
            lambda line: line.product_id == cls.option)
        cls.beneficiary_vals = {
            'first_name': 'Huguette', 'last_name': 'Prévoyante', 'birth_date': '1950-03-04',
            'email': 'huguette@example.com', 'phone': '418 555-0100',
        }
