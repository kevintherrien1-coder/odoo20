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
    _order = 'deceased_id, sequence, id'

    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        required=True,
        domain=[('is_deceased', '=', True)],
        ondelete='cascade',
        index=True,
    )
    sequence = fields.Integer(string='Ordre', default=1000)
    caption = fields.Char(string='Légende')
    image_1920 = fields.Image(string='Photo', required=True)
    original_image = fields.Binary(
        string='Original',
        attachment=True,
        readonly=True,
        help="La photo en pleine résolution, sans ses renseignements cachés.",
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

    @api.constrains('deceased_id')
    def _check_album_size(self):
        counts = self._read_group(
            [('deceased_id', 'in', self.deceased_id.ids)], ['deceased_id'], ['__count'])
        for deceased, count in counts:
            if count > MAX_PHOTOS:
                raise ValidationError(self.env._(
                    "L'album de %(name)s est complet : %(count)s photos au maximum.",
                    name=deceased.name, count=MAX_PHOTOS,
                ))

    @api.constrains('caption')
    def _check_caption_length(self):
        if any(len(photo.caption or '') > CAPTION_MAX_LENGTH for photo in self):
            raise ValidationError(self.env._("Une légende compte %s caractères au maximum.", CAPTION_MAX_LENGTH))

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._with_clean_image(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._with_clean_image(vals))

    @api.model
    def _with_clean_image(self, vals):
        """Replace a new photo of ``vals`` by its cleaned copy, kept as original."""
        if not vals.get('image_1920'):
            return vals
        value = self._fields['image_1920'].convert_to_cache(vals['image_1920'], self)
        image = self._clean_image(value.content)
        return {**vals, 'image_1920': image, 'original_image': image}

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
