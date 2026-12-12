from odoo import api, models

# Every event that can complete a step refreshes the steps of its case.


def _refresh(records):
    records.env['project.task']._assist_refresh_cases(records.case_id)


class OfuneroDeathDeclaration(models.Model):
    _inherit = 'ofunero.death.declaration'

    def write(self, vals):
        result = super().write(vals)
        if 'state' in vals:
            _refresh(self)
        return result


class OfuneroForm(models.Model):
    _inherit = 'ofunero.form'

    def write(self, vals):
        result = super().write(vals)
        _refresh(self)
        return result


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    def write(self, vals):
        result = super().write(vals)
        if 'invitation_date' in vals:
            _refresh(self)
        return result


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    @api.model_create_multi
    def create(self, vals_list):
        bookings = super().create(vals_list)
        _refresh(bookings)
        return bookings

    def write(self, vals):
        result = super().write(vals)
        if {'state', 'event_type', 'show_on_obituary', 'task_id', 'case_id'} & set(vals):
            _refresh(self)
        return result


class OfuneroShift(models.Model):
    _inherit = 'ofunero.shift'

    @api.model_create_multi
    def create(self, vals_list):
        shifts = super().create(vals_list)
        _refresh(shifts.booking_id)
        return shifts

    def write(self, vals):
        result = super().write(vals)
        if {'employee_id', 'vehicle_id', 'state'} & set(vals):
            _refresh(self.booking_id)
        return result


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    def write(self, vals):
        result = super().write(vals)
        if {'obituary_html', 'obituary_published', 'obituary_approval_state', 'meeting_date'} & set(vals):
            self.env['project.task']._assist_refresh_cases(self)
        return result
