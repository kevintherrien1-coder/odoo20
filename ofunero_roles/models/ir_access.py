from odoo import api, models

# Permissions the funeral modules give to every internal user (or to every
# contact creator), narrowed here to the Conseiller role: the death
# declarations, forms, signatures, contracts, condolences, photos and the
# family's data are not an employee's business. The base modules cannot
# depend on this one, so their rows are moved to the role by XML id; the
# value is the group to give back when this module is uninstalled.
# The Employé role keeps reading the cases, the relatives, the rooms and the
# bookings (security/ir.access.csv): Ma journée, the schedule and the transfers
# show them.
ADVISOR_PERMISSIONS = {
    'funeral_deceased.access_ofunero_funeral_case_internal': 'base.group_user',
    'funeral_family.access_ofunero_family_member_internal': 'base.group_user',
    'funeral_family.access_ofunero_death_declaration_internal': 'base.group_user',
    'funeral_family.access_ofunero_family_step_internal': 'base.group_user',
    'funeral_family.access_ofunero_family_step_done_internal': 'base.group_user',
    'funeral_condolences.access_ofunero_condolence_internal': 'base.group_user',
    'funeral_room.access_ofunero_room_internal': 'base.group_user',
    'funeral_room.access_ofunero_room_booking_internal': 'base.group_user',
    'funeral_room.access_ofunero_delivery_service_internal': 'base.group_user',
    'funeral_room.access_ofunero_room_slot_finder_internal': 'base.group_user',
    'funeral_room.access_ofunero_room_slot_finder_line_internal': 'base.group_user',
    'funeral_portal.access_ofunero_family_invite_partner_manager': 'base.group_partner_manager',
    'funeral_portal.access_ofunero_family_invite_line_partner_manager': 'base.group_partner_manager',
    'funeral_portal.access_ofunero_family_access_request_internal': 'base.group_user',
    'funeral_album.access_ofunero_album_photo_internal': 'base.group_user',
    'funeral_forms.access_ofunero_form_type_internal': 'base.group_user',
    'funeral_forms.access_ofunero_form_internal': 'base.group_user',
    'funeral_forms.access_ofunero_form_sign_internal': 'base.group_user',
    'funeral_meeting.access_ofunero_meeting_item_internal': 'base.group_user',
    'funeral_meeting.access_ofunero_meeting_check_internal': 'base.group_user',
}


class IrAccess(models.Model):
    _inherit = 'ir.access'

    @api.model
    def _ofunero_apply_access_roles(self):
        """Give the permissions of ADVISOR_PERMISSIONS to the Conseiller role.

        Called from the module's data, so on every install and update: an
        update of a funeral module reloads its rows with their own group, and
        the update of this module, which depends on it, moves them back.
        """
        self._ofunero_set_access_group(lambda _original: self.env.ref('ofunero_roles.group_advisor'))

    @api.model
    def _ofunero_restore_access_roles(self):
        """Give the rows their original group back, before the roles disappear
        (their deletion would delete the rows with them)."""
        self._ofunero_set_access_group(lambda original: self.env.ref(original))

    @api.model
    def _ofunero_set_access_group(self, get_group):
        for xmlid, original in ADVISOR_PERMISSIONS.items():
            access = self.env.ref(xmlid, raise_if_not_found=False)
            if access:
                group = get_group(original)
                if access.group_id != group:
                    access.group_id = group
