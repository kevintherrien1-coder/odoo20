# Passe en français (fr_CA) les contacts restés en anglais (en_US) parce que la
# langue par défaut de la base était l'anglais (voir funeral_deceased,
# res.partner._ofunero_set_default_lang). Les courriels et factures envoyés à
# ces contacts sortaient en anglais.
#
#   powershell -File dev/odoo.ps1 shell dev/fix_partner_lang.py
#
# Les utilisateurs internes gardent leur langue (c'est celle de leur interface).
# Le script affiche les contacts changés : pour revenir en arrière, remettre
# lang = 'en_US' sur ces ids.
partners = env['res.partner'].with_context(active_test=False).search([
    ('lang', '=', 'en_US'),
    '|', ('user_ids', '=', False), ('user_ids.share', '=', True),
])
if 'fr_CA' not in dict(env['res.lang'].get_installed()):
    print("fr_CA n'est pas active : rien à faire.")
else:
    for partner in partners:
        print("fr_CA <- en_US : %s %s" % (partner.id, partner.display_name))
    partners.write({'lang': 'fr_CA'})
    env.cr.commit()
    print("%s contact(s) passé(s) en français ; ids : %s" % (len(partners), partners.ids))
