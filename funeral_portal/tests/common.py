from odoo.tests import new_test_user


class FamilyCommon:
    """Records shared by the family portal tests."""

    @classmethod
    def _create_family_records(cls):
        Partner = cls.env['res.partner']
        cls.Member = cls.env['ofunero.family.member']
        cls.deceased = Partner.create({'name': 'Jeanne Tremblay', 'is_deceased': True})
        cls.other_deceased = Partner.create({'name': 'Paul Gagnon', 'is_deceased': True})

    @classmethod
    def _create_portal_relative(cls, login, role, deceased=None, name=None):
        user = new_test_user(
            cls.env, login=login, password=login + '-password', groups='base.group_portal',
            name=name or login.capitalize(), email='%s@example.com' % login,
        )
        member = cls.Member.create({
            'deceased_id': (deceased or cls.deceased).id,
            'partner_id': user.partner_id.id,
            'relation': 'child',
            'portal_role': role,
        })
        return user, member

    @classmethod
    def _add_relative(cls, role='reader', deceased=None, **partner_values):
        partner = cls.env['res.partner'].create({
            'name': 'Marc Roy', 'email': 'marc@example.com', **partner_values,
        })
        return cls.Member.create({
            'deceased_id': (deceased or cls.deceased).id,
            'partner_id': partner.id,
            'relation': 'sibling',
            'portal_role': role,
        })

    def _mails_to(self, partner):
        return self.env['mail.mail'].sudo().search([('recipient_ids', 'in', partner.ids)])
