from odoo import api, models

# Demo task template -> automatic deadline (reference, offset, unit, direction),
# and the same for some of its sub-tasks, found by name.
DEMO_TASK_DEADLINES = {
    'task_template_transfer': (('start', 2, 'hours', 'after'), {}),
    'task_template_paperwork': (('start', 1, 'days', 'after'), {}),
    'task_template_coordination': (('start', 1, 'days', 'after'), {
        "Fixer la rencontre avec la famille": ('start', 4, 'hours', 'after'),
    }),
    'task_template_embalming': (('start', 1, 'days', 'after'), {
        "Obtenir l'autorisation écrite de la famille": ('start', 4, 'hours', 'after'),
    }),
    'task_template_presentation': (('start', 2, 'days', 'after'), {}),
    'task_template_visitation': (('own_booking', 0, 'hours', 'before'), {
        "Réserver la salle d'exposition": ('start', 1, 'days', 'after'),
        "Installer le registre et les signets": ('own_booking', 1, 'hours', 'before'),
        "Vérifier les heures sur l'avis de décès": ('own_booking', 2, 'days', 'before'),
    }),
    'task_template_visitation_extra': (('own_booking', 0, 'hours', 'before'), {}),
    'task_template_ceremony_room': (('own_booking', 0, 'hours', 'before'), {
        "Réserver la salle de cérémonie": ('start', 1, 'days', 'after'),
        "Confirmer le célébrant": ('own_booking', 3, 'days', 'before'),
        "Choisir la musique et les textes avec la famille": ('own_booking', 2, 'days', 'before'),
        "Préparer le programme": ('own_booking', 1, 'days', 'before'),
    }),
    'task_template_ceremony_church': (('own_booking', 0, 'hours', 'before'), {
        "Réserver l'église auprès de la paroisse": ('start', 1, 'days', 'after'),
        "Prévoir les porteurs": ('own_booking', 2, 'days', 'before'),
    }),
    'task_template_cremation': (('start', 3, 'days', 'after'), {
        "Faire signer l'autorisation de crémation par le répondant": ('start', 1, 'days', 'after'),
    }),
    'task_template_hearse': (('ceremony', 2, 'days', 'before'), {}),
    'task_template_family_car': (('ceremony', 2, 'days', 'before'), {}),
    'task_template_online_notice': (('start', 1, 'days', 'after'), {}),
    'task_template_tribute_video': (('ceremony', 1, 'days', 'before'), {
        "Recueillir les photos (album de l'espace famille)": ('ceremony', 3, 'days', 'before'),
    }),
    'task_template_webcast': (('ceremony', 1, 'days', 'before'), {}),
    'task_template_reception': (('ceremony', 3, 'days', 'before'), {}),
    'task_template_death_certificate': (('death', 7, 'days', 'after'), {}),
    'task_template_newspaper_notice': (('ceremony', 3, 'days', 'before'), {
        "Vérifier la parution": ('ceremony', 1, 'days', 'before'),
    }),
    'task_template_cemetery_fees': (('own_booking', 0, 'hours', 'before'), {
        "Réserver l'ouverture et la fermeture de la fosse": ('ceremony', 3, 'days', 'before'),
    }),
    'task_template_parish_fees': (('ceremony', 0, 'days', 'after'), {}),
}


class ProjectTask(models.Model):
    _inherit = 'project.task'

    @api.model
    def _funeral_demo_set_task_deadlines(self):
        """Give the demo task templates their automatic deadlines.

        Called by the data file at install and by the migration on existing
        databases (the templates are ``noupdate``). Tasks already set are kept.
        """
        def values(rule):
            reference, offset, unit, direction = rule
            return {'deadline_reference': reference, 'deadline_offset': offset,
                    'deadline_unit': unit, 'deadline_direction': direction}

        for xmlid, (rule, sub_rules) in DEMO_TASK_DEADLINES.items():
            template = self.env.ref(f'funeral_website_demo.{xmlid}', raise_if_not_found=False)
            if not template:
                continue
            if not template.deadline_reference:
                template.write(values(rule))
            for child in template.child_ids:
                if child.name in sub_rules and not child.deadline_reference:
                    child.write(values(sub_rules[child.name]))
