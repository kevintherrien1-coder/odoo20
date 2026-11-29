from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OfuneroFamilyStep(models.Model):
    """A procedure a family has to think of after a death."""

    _name = 'ofunero.family.step'
    _description = 'Démarche après un décès'
    _order = 'sequence, id'

    name = fields.Char(string='Démarche', required=True, translate=True)
    description = fields.Text(string='Explication', translate=True)
    url = fields.Char(string='Page officielle')
    sequence = fields.Integer(string='Ordre', default=10)
    active = fields.Boolean(string='Active', default=True)

    @api.constrains('url')
    def _check_url(self):
        # Shown as a link to the families: web pages only.
        if any(step.url and not step.url.startswith(('https://', 'http://')) for step in self):
            raise ValidationError(self.env._("L'adresse d'une démarche commence par https://."))


class OfuneroFamilyStepDone(models.Model):
    """A procedure the family of a deceased has completed."""

    _name = 'ofunero.family.step.done'
    _description = 'Démarche faite'
    _rec_name = 'step_id'
    _order = 'deceased_id, step_id'

    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        required=True,
        domain=[('is_deceased', '=', True)],
        ondelete='cascade',
    )
    step_id = fields.Many2one(
        'ofunero.family.step', string='Démarche', required=True, ondelete='cascade', index=True)
    done_date = fields.Date(string='Faite le', default=fields.Date.context_today, required=True)
    done_by_id = fields.Many2one(
        'res.partner',
        string='Cochée par',
        default=lambda self: self.env.user.partner_id,
        ondelete='set null',
        index='btree_not_null',
    )

    _unique_step = models.Constraint(
        'UNIQUE (deceased_id, step_id)',
        "Cette démarche est déjà cochée pour ce défunt.",
    )
