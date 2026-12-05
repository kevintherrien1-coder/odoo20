import io

from PIL import Image, ImageOps

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.binary import BinaryBytes
from odoo.tools.image import IMAGE_MAX_RESOLUTION

MAX_PHOTO_SIZE = 15 * 1024 * 1024
MAX_PHOTOS = 200
CAPTION_MAX_LENGTH = 200
ACCEPTED_FORMATS = ('JPEG', 'PNG', 'WEBP')
# Brands found at bytes 8 to 12 of the HEIC photos of recent phones.
HEIC_BRANDS = (b'heic', b'heix', b'heif', b'mif1', b'hevc')


class OfuneroAlbumPhoto(models.Model):
    _name = 'ofunero.album.photo'
    _description = "Photo de l'album du défunt"
    _inherit = ['image.mixin']
    _order = 'case_id, sequence, id'

    case_id = fields.Many2one(
        'ofunero.funeral.case',
        string='Dossier funéraire',
        required=True,
        ondelete='cascade',
        index=True,
    )
    sequence = fields.Integer(string='Ordre', help="Les nouvelles photos vont à la fin de l'album.")
    caption = fields.Char(string='Légende')
    image_1920 = fields.Image(string='Photo', required=True)
    original_image = fields.Binary(
        string='Original',
        attachment=True,
        readonly=True,
        help="La photo en pleine résolution, sans ses renseignements cachés.",
    )
    is_edited = fields.Boolean(string='Retouchée', readonly=True, copy=False)
    show_on_obituary = fields.Boolean(
        string="Sur l'avis de décès",
        copy=False,
        help="Rend la photo publique, sur l'avis de décès publié. Masquée par défaut.",
    )
    uploaded_by_id = fields.Many2one(
        'res.partner',
        string='Ajoutée par',
        readonly=True,
        ondelete='set null',
        index='btree_not_null',
        default=lambda self: self.env.user.partner_id,
    )

    @api.depends('caption')
    def _compute_display_name(self):
        for photo in self:
            photo.display_name = photo.caption or self.env._("Photo %s", photo.id or '')

    @api.constrains('case_id')
    def _check_album_size(self):
        counts = self._read_group(
            [('case_id', 'in', self.case_id.ids)], ['case_id'], ['__count'])
        for deceased, count in counts:
            if count > MAX_PHOTOS:
                raise ValidationError(self.env._(
                    "L'album de %(name)s est complet : %(count)s photos au maximum.",
                    name=deceased.deceased_name, count=MAX_PHOTOS,
                ))

    @api.constrains('caption')
    def _check_caption_length(self):
        if any(len(photo.caption or '') > CAPTION_MAX_LENGTH for photo in self):
            raise ValidationError(self.env._("Une légende compte %s caractères au maximum.", CAPTION_MAX_LENGTH))

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [self._with_clean_image(vals) for vals in vals_list]
        self._set_last_positions(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        # Writing a picture replaces the photo, original included. Editing it
        # goes through _set_edited_image, which keeps the original; the photo
        # editor of the back end asks for it with the context key below.
        if vals.get('image_1920') and self.env.context.get('funeral_album_keep_original'):
            vals = dict(vals)
            value = self._fields['image_1920'].convert_to_cache(vals.pop('image_1920'), self)
            for photo in self:
                photo._set_edited_image(value.content)
            if not vals:
                return True
        return super().write(self._with_clean_image(vals))

    @api.model
    def _set_last_positions(self, vals_list):
        """Place the new photos without a position at the end of their album."""
        new = [vals for vals in vals_list if not vals.get('sequence')]
        case_ids = [vals.get('case_id') or self.env.context.get('default_case_id') for vals in new]
        last = {
            deceased.id: sequence
            for deceased, sequence in self._read_group(
                [('case_id', 'in', list(filter(None, case_ids)))], ['case_id'], ['sequence:max'])
        }
        for vals, case_id in zip(new, case_ids):
            last[case_id] = vals['sequence'] = (last.get(case_id) or 0) + 10

    @api.model
    def _with_clean_image(self, vals):
        """Replace a new photo of ``vals`` by its cleaned copy, kept as original."""
        if not vals.get('image_1920'):
            return vals
        value = self._fields['image_1920'].convert_to_cache(vals['image_1920'], self)
        image = self._clean_image(value.content)
        return {**vals, 'image_1920': image, 'original_image': image, 'is_edited': False}

    @api.model
    def _clean_image(self, content):
        """Return the photo upright, in its full resolution and without any of
        its metadata (GPS position, camera, date).
        """
        if len(content) > MAX_PHOTO_SIZE:
            raise UserError(self.env._("La photo dépasse %s Mo.", MAX_PHOTO_SIZE // (1024 * 1024)))
        if content[4:8] == b'ftyp' and content[8:12] in HEIC_BRANDS:
            raise UserError(self.env._(
                "Le format HEIC n'est pas pris en charge. Envoyez la photo en JPEG."))
        invalid = self.env._("Ce fichier n'est pas une photo JPEG, PNG ou WebP lisible.")
        try:
            image = Image.open(io.BytesIO(content))
            if image.format not in ACCEPTED_FORMATS:
                raise UserError(invalid)
            # Checked on the header, before decoding the pixels.
            if image.width * image.height > IMAGE_MAX_RESOLUTION:
                raise UserError(self.env._(
                    "La photo dépasse %s millions de pixels.", int(IMAGE_MAX_RESOLUTION // 1e6)))
            profile = image.info.get('icc_profile')
            image = ImageOps.exif_transpose(image)
            transparent = image.mode in ('RGBA', 'LA') or 'transparency' in image.info
            image = image.convert('RGBA' if transparent else 'RGB')
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            raise UserError(invalid)
        # Only the pixels and the colour profile go into the new file.
        clean = Image.new(image.mode, image.size)
        clean.paste(image)
        output = io.BytesIO()
        options = {'icc_profile': profile} if profile else {}
        if transparent:
            clean.save(output, 'PNG', optimize=True, **options)
        else:
            clean.save(output, 'JPEG', quality=92, optimize=True, **options)
        return BinaryBytes(output.getvalue())

    def _set_edited_image(self, content):
        """Show an edited version of the photo; the original is kept."""
        self.ensure_one()
        super().write({'image_1920': self._clean_image(content), 'is_edited': True})

    def action_restore_original(self):
        for photo in self.filtered('is_edited'):
            photo._restore_original()
        return True

    def _restore_original(self):
        self.ensure_one()
        # Already clean: written as it is, the original itself does not change.
        super().write({'image_1920': self.original_image, 'is_edited': False})

    def _move(self, offset):
        """Move one place towards the start (-1) or the end (1) of the album."""
        self.ensure_one()
        photos = list(self.case_id.album_photo_ids.sorted(lambda p: (p.sequence, p.id)))
        position = photos.index(self)
        target = position + offset
        if not 0 <= target < len(photos):
            return False
        photos[position], photos[target] = photos[target], photos[position]
        self._number(photos)
        return True

    @api.model
    def _reorder(self, deceased, photo_ids):
        """Put the album of ``deceased`` in the order of ``photo_ids``. Photos
        left out, added meanwhile for instance, stay after the listed ones.
        """
        photos = deceased.album_photo_ids.sorted(lambda p: (p.sequence, p.id))
        by_id = {photo.id: photo for photo in photos}
        if len(set(photo_ids)) != len(photo_ids) or not set(photo_ids) <= set(by_id):
            raise UserError(self.env._("L'album a changé. Actualisez la page."))
        listed = [by_id[photo_id] for photo_id in photo_ids]
        self._number(listed + [photo for photo in photos if photo.id not in set(photo_ids)])

    @api.model
    def _number(self, photos):
        for rank, photo in enumerate(photos, start=1):
            if photo.sequence != rank * 10:
                photo.sequence = rank * 10
