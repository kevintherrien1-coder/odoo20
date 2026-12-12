from odoo import api, models
from odoo.fields import Command

# Standard Odoo apps a funeral home employee never needs: Direction only.
# Looked up by XML id so that a missing optional module is simply skipped.
DIRECTION_ONLY_MENUS = (
    'mail.menu_root_discuss',
    'contacts.menu_contacts',
    'sale.sale_menu_root',
    'spreadsheet_dashboard.spreadsheet_dashboard_menu_root',
    'project.menu_main_pm',
    'website.menu_website_configuration',
    'hr.menu_hr_root',
)
# Apps that repeat Ma journée (personal to-dos next to the tasks and reminders of the
# cases): hidden for everyone. The to-dos stay reachable from the activities menu.
HIDDEN_MENUS = (
    'project_todo.menu_todo_todos',
)
# Technical apps: administrators only.
SYSTEM_ONLY_MENUS = (
    'base.menu_management',
    'base.menu_tests',
)


class IrUiMenu(models.Model):
    _inherit = 'ir.ui.menu'

    @api.model
    def _ofunero_apply_menu_roles(self):
        """Hide the standard apps from employees and advisors.

        Called from the module's data, so on every install and update: an update
        of a standard module that gives its menu back its own groups is undone
        by the next update of this module, which depends on it.
        """
        system = self.env.ref('base.group_system')
        direction = self.env.ref('ofunero_roles.group_manager')
        for xmlids, groups in ((DIRECTION_ONLY_MENUS, direction | system), (SYSTEM_ONLY_MENUS, system)):
            for xmlid in xmlids:
                menu = self.env.ref(xmlid, raise_if_not_found=False)
                if menu:
                    menu.group_ids = [Command.set(groups.ids)]
        for xmlid in HIDDEN_MENUS:
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if menu:
                menu.active = False
