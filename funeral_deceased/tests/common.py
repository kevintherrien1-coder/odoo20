# What a website adds to its pages, and private pages must leave out.
TRACKER_MARKERS = (
    'G-FUNERALTEST',
    'plausible_script',
    'funeral-custom-head',
    'funeral-custom-footer',
    'website_cookies_bar',
)


def enable_website_trackers(env):
    env.ref('base.default_website').write({
        'google_analytics_key': 'G-FUNERALTEST',
        'plausible_shared_key': 'funeral-test-key',
        'plausible_site': 'example.test',
        'custom_code_head': '<script>/* funeral-custom-head */</script>',
        'custom_code_footer': '<script>/* funeral-custom-footer */</script>',
        'cookies_bar': True,
    })


def create_funeral_case(env, name, **values):
    """Create the funeral case of a deceased person named ``name`` (first word: first name)."""
    first_name, _separator, last_name = name.partition(' ')
    values.setdefault('death_date', '2026-11-20')
    return env['ofunero.funeral.case'].create({'first_name': first_name, 'last_name': last_name, **values})


# With ofunero_roles installed, the funeral models belong to its roles instead
# of every internal user (see ofunero_roles/models/ir_access.py). A test user
# working on the cases gets the role; without ofunero_roles, nothing changes.
# BaseCommon ignores a group of ``_test_user_groups`` whose module is absent.
ADVISOR_ROLE = 'ofunero_roles.group_advisor'
EMPLOYEE_ROLE = 'ofunero_roles.group_employee'


def staff_groups(env, groups, role=ADVISOR_ROLE):
    """``groups`` (comma-separated XML ids), plus ``role`` when ofunero_roles is installed."""
    return '%s,%s' % (groups, role) if env.ref(role, raise_if_not_found=False) else groups
