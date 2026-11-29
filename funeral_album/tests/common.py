import io

from PIL import Image

# EXIF tags: orientation, camera maker and the GPS block.
ORIENTATION_TAG = 0x0112
MAKE_TAG = 0x010F
GPS_TAG = 0x8825
ROTATE_90 = 6


def picture(size=(40, 20), image_format='JPEG', mode='RGB', exif=False):
    """Return the bytes of a plain test picture."""
    image = Image.new(mode, size, 'white' if mode != 'RGBA' else (255, 0, 0, 128))
    options = {}
    if exif:
        data = Image.Exif()
        data[ORIENTATION_TAG] = ROTATE_90
        data[MAKE_TAG] = 'Test camera'
        data.get_ifd(GPS_TAG)[1] = 'N'
        options['exif'] = data
    output = io.BytesIO()
    image.save(output, image_format, **options)
    return output.getvalue()


def opened(binary):
    return Image.open(io.BytesIO(binary.content))
