from odoo import api, models
from odoo.fields import Command

# Demo item -> task template created when its contract is confirmed.
DEMO_TASK_TEMPLATES = {
    'product_transfer': 'task_template_transfer',
    'product_paperwork': 'task_template_paperwork',
    'product_coordination': 'task_template_coordination',
    'product_embalming': 'task_template_embalming',
    'product_presentation': 'task_template_presentation',
    'product_visitation': 'task_template_visitation',
    'product_visitation_extra': 'task_template_visitation_extra',
    'product_ceremony_room': 'task_template_ceremony_room',
    'product_ceremony_church': 'task_template_ceremony_church',
    'product_cremation': 'task_template_cremation',
    'product_hearse': 'task_template_hearse',
    'product_family_car': 'task_template_family_car',
    'product_online_notice': 'task_template_online_notice',
    'product_tribute_video': 'task_template_tribute_video',
    'product_webcast': 'task_template_webcast',
    'product_reception': 'task_template_reception',
    'product_death_certificate': 'task_template_death_certificate',
    'product_newspaper_notice': 'task_template_newspaper_notice',
    'product_cemetery_fees': 'task_template_cemetery_fees',
    'product_parish_fees': 'task_template_parish_fees',
}

# Demo item -> shifts its operation needs:
# (role or vehicle category xmlid, quantity, minutes before, minutes after).
DEMO_STAFF_NEEDS = {
    'product_transfer': [
        ('funeral_staffing.role_driver', 1, 0, 0),
        ('funeral_staffing.role_bearer', 1, 0, 0),
        ('funeral_website_demo.vehicle_category_transfer', 1, 0, 0),
    ],
    'product_embalming': [('funeral_staffing.role_embalmer', 1, 0, 0)],
    'product_visitation': [
        ('funeral_staffing.role_counselor', 1, 30, 15),
        ('funeral_staffing.role_reception', 2, 30, 15),
    ],
    'product_visitation_extra': [
        ('funeral_staffing.role_counselor', 1, 30, 15),
        ('funeral_staffing.role_reception', 1, 30, 15),
    ],
    'product_ceremony_room': [
        ('funeral_staffing.role_counselor', 1, 60, 30),
        ('funeral_staffing.role_celebrant', 1, 30, 0),
        ('funeral_staffing.role_bearer', 4, 30, 15),
    ],
    'product_ceremony_church': [
        ('funeral_staffing.role_counselor', 1, 60, 30),
        ('funeral_staffing.role_bearer', 4, 45, 15),
    ],
    'product_reception': [('funeral_staffing.role_reception', 1, 30, 30)],
    'product_cemetery_fees': [
        ('funeral_staffing.role_counselor', 1, 30, 15),
        ('funeral_staffing.role_driver', 1, 60, 30),
        ('funeral_website_demo.vehicle_category_hearse', 1, 60, 30),
    ],
}


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    @api.model
    def _funeral_demo_link_task_templates(self):
        """Set the demo items to create their task in the project of the case.

        Called by the data file at install and by the migration on existing
        databases (the items are ``noupdate``). Items already set are kept.
        """
        project_template = self.env.ref('funeral_website_demo.project_template_funeral_case', raise_if_not_found=False)
        if not project_template:
            return
        company = self.env.ref('base.main_company')
        for product_xmlid, task_xmlid in DEMO_TASK_TEMPLATES.items():
            product = self.env.ref(f'funeral_website_demo.{product_xmlid}', raise_if_not_found=False)
            task = self.env.ref(f'funeral_website_demo.{task_xmlid}', raise_if_not_found=False)
            if not product or not task:
                continue
            template = product.product_tmpl_id.with_company(company)
            if template.service_tracking not in (False, 'no'):
                continue
            template.write({
                'service_tracking': 'task_in_project',
                'project_template_id': project_template.id,
                'task_template_id': task.id,
            })

    @api.model
    def _funeral_demo_set_staff_needs(self):
        """Give the demo items the shifts their operation needs.

        Called by the data file at install and by the migration on existing
        databases (the items are ``noupdate``). Items with needs are kept.
        """
        for product_xmlid, needs in DEMO_STAFF_NEEDS.items():
            product = self.env.ref(f'funeral_website_demo.{product_xmlid}', raise_if_not_found=False)
            if not product or product.product_tmpl_id.staff_need_ids:
                continue
            lines = []
            for sequence, (xmlid, quantity, before, after) in enumerate(needs, 1):
                record = self.env.ref(xmlid, raise_if_not_found=False)
                if not record:
                    continue
                vals = {'sequence': sequence, 'quantity': quantity, 'minutes_before': before, 'minutes_after': after}
                if record._name == 'ofunero.staff.role':
                    vals.update(resource_type='employee', role_id=record.id)
                else:
                    vals.update(resource_type='vehicle', vehicle_category_id=record.id)
                lines.append(Command.create(vals))
            product.product_tmpl_id.staff_need_ids = lines
