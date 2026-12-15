def _defer_ca_accounting(env):
    """Set up the Canadian accounting once the registry is fully loaded.

    `account` loads the chart guessed for the company in the `_register_hook`
    of `ir.module.module` (registry attribute `_auto_install_template`); ours
    runs right after it, so it sees that chart and can replace it while the
    company has no journal item.
    """
    pending = getattr(env.registry, '_auto_install_template', None)

    def setup(env):
        if pending:
            pending(env)
        env['res.company']._funeral_demo_setup_ca_accounting()

    env.registry._auto_install_template = setup


def _post_init_hook(env):
    _defer_ca_accounting(env)
