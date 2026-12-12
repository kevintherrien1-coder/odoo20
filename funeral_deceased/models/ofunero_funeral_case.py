from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools import is_html_empty

# Identity fields kept on the person, edited from the case.
PARTNER_FIELDS = (
    'first_name', 'last_name', 'usual_name', 'birth_name', 'birth_date', 'birth_place',
    'death_date', 'death_place', 'image_1920',
    'street', 'street2', 'city', 'state_id', 'zip', 'country_id',
)


class OfuneroFuneralCase(models.Model):
    _name = 'ofunero.funeral.case'
    _description = 'Dossier funéraire'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(
        string='N° de dossier', required=True, readonly=True, copy=False, default='/', index='trigram')
    partner_id = fields.Many2one(
        'res.partner',
        string='Personne concernée',
        required=True,
        ondelete='restrict',
        index=True,
        domain=[('is_company', '=', False)],
        tracking=True,
    )
    stage = fields.Selection(
        selection=[
            ('end_of_life', 'Fin de vie'),
            ('first_call', 'Premier appel'),
            ('arrangements', 'Arrangements'),
            ('service', 'Service'),
            ('disposition', 'Disposition'),
            ('closed', 'Clôturé'),
        ],
        string='Étape',
        default='first_call',
        required=True,
        group_expand=True,
        tracking=True,
    )
    user_id = fields.Many2one(
        'res.users', string='Conseiller responsable', default=lambda self: self.env.user, tracking=True)
    company_id = fields.Many2one(
        'res.company', string='Société', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')

    # The person: stored on the contact, edited here.
    deceased_name = fields.Char(related='partner_id.name', string='Nom')
    image_1920 = fields.Image(related='partner_id.image_1920', readonly=False)
    image_128 = fields.Image(related='partner_id.image_128')
    first_name = fields.Char(related='partner_id.first_name', readonly=False)
    last_name = fields.Char(related='partner_id.last_name', readonly=False)
    usual_name = fields.Char(related='partner_id.usual_name', readonly=False)
    birth_name = fields.Char(related='partner_id.birth_name', readonly=False)
    birth_date = fields.Date(related='partner_id.birth_date', readonly=False)
    birth_place = fields.Char(related='partner_id.birth_place', readonly=False)
    death_date = fields.Date(related='partner_id.death_date', readonly=False)
    death_place = fields.Char(related='partner_id.death_place', readonly=False)
    is_deceased = fields.Boolean(related='partner_id.is_deceased')
    street = fields.Char(related='partner_id.street', readonly=False)
    street2 = fields.Char(related='partner_id.street2', readonly=False)
    city = fields.Char(related='partner_id.city', readonly=False)
    state_id = fields.Many2one(related='partner_id.state_id', readonly=False)
    zip = fields.Char(related='partner_id.zip', readonly=False)
    country_id = fields.Many2one(related='partner_id.country_id', readonly=False)
    age = fields.Integer(string='Âge', compute='_compute_age')

    # The funeral
    disposition_type = fields.Selection(
        selection=[
            ('burial', 'Inhumation'),
            ('cremation', 'Crémation'),
            ('body_donation', 'Don au corps'),
            ('other', 'Autre'),
        ],
        string='Type de disposition',
        tracking=True,
    )
    funeral_date = fields.Datetime(string='Date des funérailles', tracking=True)
    funeral_place = fields.Char(string='Lieu des funérailles')
    responsible_partner_id = fields.Many2one(
        'res.partner',
        string='Répondant',
        index='btree_not_null',
        tracking=True,
        help="La personne qui signe le contrat et reçoit la facture.",
    )
    note = fields.Html(string='Notes internes')

    # The obituary
    heading_label = fields.Char(
        string="Titre de l'avis",
        translate=True,
        help="Texte affiché au-dessus du nom sur la page d'avis de décès. Vide : « En souvenir de ».",
    )
    obituary_html = fields.Html(
        string='Avis de décès',
        translate=True,
        sanitize=True,
        help="Texte de l'avis de décès publié sur le site.",
    )
    has_obituary = fields.Boolean(string='A un avis', compute='_compute_has_obituary', store=True)
    obituary_published = fields.Boolean(
        string='Avis publié',
        tracking=True,
        help="Si coché, l'avis de décès est visible publiquement sur le site.",
    )

    # Contract and purchases
    # Restricted: an employee without sales or purchase rights still opens the case.
    sale_order_ids = fields.One2many('sale.order', 'case_id', string='Contrat', groups='sales_team.group_sale_salesman')
    disposition_warning = fields.Char(
        string='Item hors disposition', compute='_compute_disposition_warning',
        groups='sales_team.group_sale_salesman')
    purchase_order_ids = fields.One2many('purchase.order', 'case_id', string='Achats', groups='purchase.group_purchase_user')
    contract_amount = fields.Monetary(
        string='Montant du contrat', compute='_compute_contract', groups='sales_team.group_sale_salesman')
    contract_status = fields.Selection(
        selection=[
            ('none', 'Aucun'),
            ('quotation', 'Devis'),
            ('signed', 'Signé'),
            ('paid', 'Payé'),
        ],
        string='Statut du contrat',
        compute='_compute_contract',
        groups='sales_team.group_sale_salesman',
    )
    purchase_order_count = fields.Integer(
        string="Nombre d'achats", compute='_compute_purchase_order_count', groups='purchase.group_purchase_user')

    _unique_partner = models.Constraint(
        'UNIQUE (partner_id)',
        "Cette personne a déjà un dossier funéraire.",
    )

    @api.depends('birth_date', 'death_date')
    def _compute_age(self):
        today = fields.Date.context_today(self)
        for case in self:
            if case.birth_date:
                case.age = relativedelta(case.death_date or today, case.birth_date).years
            else:
                case.age = 0

    @api.depends('obituary_html')
    def _compute_has_obituary(self):
        for case in self:
            case.has_obituary = not is_html_empty(case.obituary_html)

    @api.depends('sale_order_ids.state', 'sale_order_ids.disposition_warning')
    def _compute_disposition_warning(self):
        for case in self:
            orders = case.sale_order_ids.filtered(lambda order: order.state != 'cancel')
            case.disposition_warning = ' '.join(filter(None, orders.mapped('disposition_warning'))) or False

    @api.depends('sale_order_ids.state', 'sale_order_ids.amount_total', 'sale_order_ids.invoice_ids.payment_state')
    def _compute_contract(self):
        for case in self:
            orders = case.sale_order_ids.filtered(lambda order: order.state != 'cancel')
            signed = orders.filtered(lambda order: order.state == 'sale')
            case.contract_amount = sum((signed or orders).mapped('amount_total'))
            if not orders:
                case.contract_status = 'none'
            elif not signed:
                case.contract_status = 'quotation'
            elif case._is_contract_paid(signed):
                case.contract_status = 'paid'
            else:
                case.contract_status = 'signed'

    @api.model
    def _is_contract_paid(self, orders):
        invoices = orders.invoice_ids.filtered(lambda move: move.state == 'posted')
        return (
            all(order.invoice_status == 'invoiced' for order in orders)
            and bool(invoices)
            and all(move.payment_state in ('paid', 'in_payment', 'reversed') for move in invoices)
        )

    def _compute_purchase_order_count(self):
        counts = dict(self.env['purchase.order']._read_group(
            [('case_id', 'in', self.ids)], ['case_id'], ['__count']))
        for case in self:
            case.purchase_order_count = counts.get(case, 0)

    @api.model_create_multi
    def create(self, vals_list):
        Partner = self.env['res.partner']
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('ofunero.funeral.case') or '/'
            if not vals.get('partner_id'):
                # A new person, entered from the case: create their contact.
                partner_vals = {name: vals.pop(name) for name in PARTNER_FIELDS if name in vals}
                partner_vals['name'] = Partner._compose_name(
                    partner_vals.get('first_name'), partner_vals.get('last_name'), False,
                ) or self.env._("Nouvelle personne")
                vals['partner_id'] = Partner.create(partner_vals).id
        return super().create(vals_list)

    def get_obituary_url(self):
        self.ensure_one()
        slug = self.partner_id._slugify(self.partner_id.name) or 'avis'
        return '/avis-de-deces/%s-%d' % (slug, self.id)

    def action_open_obituary(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': self.get_obituary_url(),
            'target': 'new',
        }

    def _get_alert_user(self, *fallbacks):
        """User who receives the automatic alerts (activities) of the case.

        The advisor in charge of the case, else the salesperson of its contract, else the
        given fallbacks, else the administrator. Only active internal users count: a case
        created from the website or by a cron can carry a public or system user.
        """
        case = self[:1]
        # sudo: the contract is restricted to sales users, only its salesperson is read.
        orders = case.sudo().sale_order_ids.filtered(lambda order: order.state != 'cancel').sorted('id')
        for user in (case.user_id, *orders.user_id, *fallbacks):
            if user and user.active and not user.share:
                return user.with_env(self.env)
        return self.env.ref('base.user_admin')

    def action_view_sale_orders(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('sale.action_quotations_with_onboarding')
        action.update({
            'domain': [('case_id', '=', self.id)],
            'context': {
                'default_case_id': self.id,
                'default_partner_id': self.responsible_partner_id.id,
            },
        })
        if len(self.sale_order_ids) == 1:
            action.update({'views': [(False, 'form')], 'res_id': self.sale_order_ids.id})
        return action

    def action_view_purchase_orders(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('purchase.purchase_rfq')
        action.update({
            'domain': [('case_id', '=', self.id)],
            'context': {'default_case_id': self.id},
        })
        return action
