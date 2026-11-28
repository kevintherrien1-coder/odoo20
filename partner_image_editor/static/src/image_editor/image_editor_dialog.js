import { Component, onMounted, onWillDestroy, proxy, signal, t, useProps } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";

// Taille maximale de la photo enregistrée: Odoo la ramène de toute façon à 1920 px.
const MAX_SIZE = 1920;
// Formats qui peuvent contenir de la transparence: on les garde en PNG.
const ALPHA_MIMETYPES = ["image/png", "image/webp", "image/gif"];

export class ImageEditorDialog extends Component {
    static template = "partner_image_editor.ImageEditorDialog";
    static components = { Dialog };

    props = useProps({
        close: t.function(),
        src: t.string(),
        // async (content: string, mimetype: string) => void; `content` est du base64 sans préfixe.
        onSave: t.function(),
    });

    imageRef = signal.ref();

    setup() {
        this.notification = useService("notification");
        this.title = _t("Edit photo").toString();
        this.ratios = [
            { id: "free", label: _t("Free"), value: NaN },
            { id: "square", label: "1:1", value: 1 },
            { id: "landscape", label: "4:3", value: 4 / 3 },
            { id: "portrait", label: "3:4", value: 3 / 4 },
        ];
        this.state = proxy({ ratio: "square", isReady: false, isSaving: false });
        this.cropper = null;
        this.objectUrl = null;
        this.isDestroyed = false;
        this.keepAlpha = false;

        onMounted(() => this.start());
        onWillDestroy(() => this.stop());
    }

    async start() {
        try {
            await loadBundle("html_editor.assets_image_cropper");
            // On passe par un blob local: Cropper.js lit les pixels et l'orientation EXIF
            // sans souci de cache ou de CORS.
            const response = await fetch(this.props.src);
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            const blob = await response.blob();
            this.keepAlpha = ALPHA_MIMETYPES.includes(blob.type);
            this.objectUrl = URL.createObjectURL(blob);
            const image = this.imageRef();
            if (this.isDestroyed || !image) {
                return;
            }
            await new Promise((resolve, reject) => {
                image.onload = resolve;
                image.onerror = reject;
                image.src = this.objectUrl;
            });
            if (this.isDestroyed) {
                return;
            }
            this.cropper = new window.Cropper(image, {
                viewMode: 1,
                dragMode: "move",
                autoCropArea: 1,
                aspectRatio: this.ratios[1].value,
                ready: () => {
                    this.state.isReady = true;
                },
            });
        } catch (error) {
            console.error(error);
            this.notification.add(_t("The photo could not be loaded."), { type: "danger" });
            this.props.close();
        }
    }

    stop() {
        this.isDestroyed = true;
        this.cropper?.destroy();
        this.cropper = null;
        if (this.objectUrl) {
            URL.revokeObjectURL(this.objectUrl);
            this.objectUrl = null;
        }
    }

    setRatio(ratio) {
        this.state.ratio = ratio.id;
        this.cropper.setAspectRatio(ratio.value);
    }

    zoom(delta) {
        this.cropper.zoom(delta);
    }

    rotate(degrees) {
        this.cropper.rotate(degrees);
    }

    flip(axis) {
        // `scaleX` / `scaleY` valent 1 ou -1: on les inverse.
        this.cropper[axis](-this.cropper.getData()[axis]);
    }

    reset() {
        this.cropper.reset();
    }

    async onSave() {
        if (!this.state.isReady || this.state.isSaving) {
            return;
        }
        this.state.isSaving = true;
        const canvas = this.cropper.getCroppedCanvas({
            maxWidth: MAX_SIZE,
            maxHeight: MAX_SIZE,
            imageSmoothingQuality: "high",
            // Pas de fond noir si le format de sortie (JPEG) ne gère pas la transparence.
            fillColor: this.keepAlpha ? "transparent" : "#fff",
        });
        if (!canvas) {
            this.state.isSaving = false;
            this.notification.add(_t("Nothing to save."), { type: "warning" });
            return;
        }
        const mimetype = this.keepAlpha ? "image/png" : "image/jpeg";
        const content = canvas.toDataURL(mimetype, 0.92).split(",")[1];
        try {
            await this.props.onSave(content, mimetype);
        } finally {
            this.state.isSaving = false;
        }
        this.props.close();
    }
}
