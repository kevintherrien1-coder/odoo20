from odoo import api, fields, models
from odoo.tools import email_normalize

AUTHOR_NAME_MAX_LENGTH = 128
MESSAGE_MAX_LENGTH = 5000
EMAIL_MAX_LENGTH = 254


class OfuneroCondolence(models.Model):
    _name = 'ofunero.condolence'
    _description = 'Message de sympathie'
    _rec_name = 'name'
    _order = 'date desc, id desc'

    name = fields.Char(
        string='Référence',
        compute='_compute_name',
        store=True,
    )
    case_id = fields.Many2one(
        'ofunero.funeral.case',
        string='Dossier funéraire',
        required=True,
        ondelete='cascade',
        index=True,
    )
    case_deceased_name = fields.Char(related='case_id.deceased_name', string='Défunt(e)')
    author_name = fields.Char(
        string="Nom de l'auteur",
        required=True,
        size=AUTHOR_NAME_MAX_LENGTH,
        help="Nom tel que saisi par la personne qui publie le message.",
    )
    author_email = fields.Char(
        string='Courriel de l’auteur',
        help="Courriel saisi dans le formulaire. Jamais affiché sur le site.",
    )
    author_id = fields.Many2one(
        'res.partner',
        string='Contact lié',
        ondelete='set null',
        index='btree_not_null',
        help="Contact Odoo associé par un employé, le cas échéant. "
             "Le formulaire public ne le remplit jamais.",
    )
    relation = fields.Selection(
        selection=[
            ('friend', 'Ami(e) de la famille'),
            ('colleague', 'Ancien(ne) collègue'),
            ('student', 'Ancien(ne) élève'),
            ('family', 'Membre de la famille'),
            ('neighbor', 'Voisin(e) / Connaissance'),
            ('other', 'Autre'),
        ],
        string='Lien avec le défunt',
        help="Lien indiqué par l'auteur, affiché sous son nom (sauf « Autre »).",
    )
    message = fields.Text(
        string='Message',
        required=True,
    )
    visibility = fields.Selection(
        selection=[
            ('public', 'Public'),
            ('family', 'Famille uniquement'),
            ('anonymous', 'Sans afficher mon nom'),
        ],
        string='Visibilité',
        default='public',
        required=True,
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Brouillon'),
            ('published', 'Publié'),
            ('rejected', 'Rejeté'),
        ],
        string='État',
        default='draft',
        required=True,
    )
    date = fields.Datetime(
        string='Date',
        default=fields.Datetime.now,
        required=True,
    )
    moderated_by = fields.Many2one(
        'res.users',
        string='Modéré par',
        readonly=True,
    )
    obituary_hidden = fields.Boolean(
        string="Masqué de l'avis",
        readonly=True,
        copy=False,
        help="Le message n'apparaît plus sur l'avis de décès public, "
             "mais la famille le voit encore dans son espace.",
    )
    obituary_hidden_by = fields.Many2one(
        'res.users',
        string='Masqué par',
        readonly=True,
        copy=False,
    )

    @api.depends('case_id.deceased_name', 'author_name')
    def _compute_name(self):
        for msg in self:
            deceased = msg.case_id.deceased_name or 'un défunt'
            author = msg.author_name or 'un proche'
            msg.name = 'Message de %s — %s' % (author, deceased)

    @api.model
    def _prepare_public_values(self, post, email_required=True):
        """Validate a message written without signing in (website, touch screen).

        :return: the values to create, always a draft to moderate, or None
        """
        def read(key):
            value = post.get(key)
            return value.strip() if isinstance(value, str) else ''

        author_name, message, raw_email = read('author_name'), read('message'), read('author_email')
        email = email_normalize(raw_email)
        if not author_name or len(author_name) > AUTHOR_NAME_MAX_LENGTH:
            return None
        if not message or len(message) > MESSAGE_MAX_LENGTH:
            return None
        if (raw_email or email_required) and (not email or len(email) > EMAIL_MAX_LENGTH):
            return None
        # Optional: an unknown value is ignored rather than rejecting the message.
        relation = read('relation')
        if relation not in dict(self._fields['relation']._description_selection(self.env)):
            relation = False
        return {
            'author_name': author_name,
            'author_email': email,
            'relation': relation,
            'message': message,
            'visibility': 'family' if post.get('is_private') else 'public',
            'state': 'draft',
        }

    def action_publish(self):
        self.ensure_one()
        self.write({
            'state': 'published',
            'moderated_by': self.env.uid,
        })

    def action_reject(self):
        self.ensure_one()
        self.write({
            'state': 'rejected',
            'moderated_by': self.env.uid,
        })

    def action_reset_to_draft(self):
        self.ensure_one()
        self.write({'state': 'draft'})

    def action_hide_from_obituary(self):
        self.write({'obituary_hidden': True, 'obituary_hidden_by': self.env.uid})

    def action_show_on_obituary(self):
        self.write({'obituary_hidden': False, 'obituary_hidden_by': False})
