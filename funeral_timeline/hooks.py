# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).


def uninstall_hook(env):
    """Remove the timeline view mode from the actions this module extended."""
    for xml_id in [
        'funeral_room.ofunero_room_booking_action',
        'funeral_staffing.ofunero_shift_action',
        'funeral_staffing.ofunero_shift_action_mine',
        'funeral_staffing.ofunero_shift_action_open',
    ]:
        action = env.ref(xml_id, raise_if_not_found=False)
        if action:
            action.view_mode = ','.join(mode for mode in action.view_mode.split(',') if mode != 'timeline')
