import { Component, onMounted, onWillDestroy, proxy, signal, t, useProps } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";
import { removeBackground } from "./background_remover";
import {
    composeBackground,
    effectiveBackground,
    getOutputMimetype,
} from "./image_composer";

// Taille maximale de la photo enregistrée: Odoo la ramène de toute façon à 1920 px.
const MAX_SIZE = 1920;
// Taille maximale de l'aperçu (en pixels du canvas).
const PREVIEW_SIZE = 240;
// Formats qui peuvent contenir de la transparence.
const ALPHA_MIMETYPES = ["image/png", "image/webp", "image/gif"];

/**
 * @param {HTMLCanvasElement} canvas
 * @returns {Promise<string>} un lien temporaire vers le canvas en PNG, à révoquer
 */
async function toObjectUrl(canvas) {
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) {
        throw new Error("The canvas could not be encoded");
    }
    return URL.createObjectURL(blob);
}

export class ImageEditorDialog extends Component {
    static template = "partner_image_editor.ImageEditorDialog";
    static components = { Dialog };

    props = useProps({
        close: t.function(),
        src: t.string(),
        // async (content: string, mimetype: string) => void | false; `content` est du base64 sans
        // préfixe.
        onSave: t.function(),
        // Ratio proposé à l'ouverture: "free", "square", "landscape" ou "portrait".
        ratio: t.string().optional("square"),
        // Retrait et choix du fond, propres aux portraits.
        withBackground: t.boolean().optional(true),
    });

    imageRef = signal.ref();
    previewRef = signal.ref();

    setup() {
        this.notification = useService("notification");
        this.title = _t("Edit photo").toString();
        this.ratios = [
            { id: "free", label: _t("Free"), value: NaN },
            { id: "square", label: "1:1", value: 1 },
            { id: "landscape", label: "4:3", value: 4 / 3 },
            { id: "portrait", label: "3:4", value: 3 / 4 },
        ];
        this.backgrounds = [
            { id: "none", label: _t("None") },
            { id: "color", label: _t("Color") },
            { id: "gradient", label: _t("Gradient") },
            { id: "image", label: _t("Image") },
        ];
        this.directions = [
            { id: "vertical", label: _t("Vertical") },
            { id: "horizontal", label: _t("Horizontal") },
            { id: "diagonal", label: _t("Diagonal") },
        ];
        this.swatches = ["#ffffff", "#f1f3f5", "#d6e4f0", "#f3e9dc", "#6c757d", "#1f3a5f"];
        this.state = proxy({
            ratio: this.props.ratio,
            isReady: false,
            isSaving: false,
            removeBackground: false,
            isRemoving: false,
            background: "none",
            color: "#ffffff",
            gradientFrom: "#ffffff",
            gradientTo: "#c9d6e2",
            direction: "vertical",
            hasBackgroundImage: false,
        });
        this.cropper = null;
        // La photo d'origine, orientée selon son EXIF, et son lien temporaire.
        this.sourceCanvas = null;
        this.sourceUrl = null;
        // La même photo découpée, calculée à la première demande puis gardée.
        this.cutoutUrl = null;
        // Image de fond choisie par l'utilisateur: hors de `state`, ce n'est pas un état réactif.
        this.backgroundImage = null;
        this.previewFrame = null;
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
            // Le navigateur applique l'orientation EXIF en dessinant la photo. On travaille
            // ensuite sur cette copie: l'originale et la découpée ont ainsi les mêmes
            // dimensions et la même orientation.
            this.sourceCanvas = await this.decodePhoto(blob);
            const sourceUrl = await toObjectUrl(this.sourceCanvas);
            if (this.isDestroyed) {
                URL.revokeObjectURL(sourceUrl);
                return;
            }
            this.sourceUrl = sourceUrl;
            const image = this.imageRef();
            if (this.isDestroyed || !image) {
                return;
            }
            await new Promise((resolve, reject) => {
                image.onload = resolve;
                image.onerror = reject;
                image.src = this.sourceUrl;
            });
            if (this.isDestroyed) {
                return;
            }
            this.cropper = new window.Cropper(image, {
                // 0: le cadre de recadrage peut dépasser la photo (zoom arrière), ce qui laisse
                // des zones vides que le fond vient remplir.
                viewMode: 0,
                dragMode: "move",
                autoCropArea: 1,
                aspectRatio: this.ratios.find((ratio) => ratio.id === this.state.ratio).value,
                ready: () => {
                    this.state.isReady = true;
                },
                crop: () => this.schedulePreview(),
            });
        } catch (error) {
            console.error(error);
            this.notification.add(_t("The photo could not be loaded."), { type: "danger" });
            this.props.close();
        }
    }

    stop() {
        this.isDestroyed = true;
        if (this.previewFrame) {
            window.cancelAnimationFrame(this.previewFrame);
            this.previewFrame = null;
        }
        this.cropper?.destroy();
        this.cropper = null;
        for (const url of [this.sourceUrl, this.cutoutUrl]) {
            if (url) {
                URL.revokeObjectURL(url);
            }
        }
        this.sourceUrl = null;
        this.cutoutUrl = null;
    }

    /**
     * @param {Blob} blob
     * @returns {Promise<HTMLCanvasElement>}
     */
    async decodePhoto(blob) {
        const url = URL.createObjectURL(blob);
        try {
            const image = new Image();
            image.src = url;
            await image.decode();
            const canvas = document.createElement("canvas");
            canvas.width = image.naturalWidth;
            canvas.height = image.naturalHeight;
            canvas.getContext("2d").drawImage(image, 0, 0);
            return canvas;
        } finally {
            URL.revokeObjectURL(url);
        }
    }

    //--------------------------------------------------------------------------
    // Recadrage
    //--------------------------------------------------------------------------

    setRatio(ratio) {
        this.state.ratio = ratio.id;
        this.cropper.setAspectRatio(ratio.value);
    }

    zoom(delta) {
        this.cropper.zoom(delta);
    }

    rotate(degrees) {
        this.cropper.rotate(degrees);
        if (this.state.ratio === "free") {
            this.fitCropToPhoto();
        }
    }

    /**
     * Show the whole photo and fit the crop box to it: after a quarter turn, a free crop box
     * would otherwise keep the former proportions, cutting the photo and leaving blank bands.
     */
    fitCropToPhoto() {
        const container = this.cropper.getContainerData();
        const photo = this.cropper.getCanvasData();
        const scale = Math.min(container.width / photo.width, container.height / photo.height);
        const width = photo.width * scale;
        this.cropper.setCanvasData({
            width,
            left: (container.width - width) / 2,
            top: (container.height - photo.height * scale) / 2,
        });
        this.cropper.setCropBoxData(this.cropper.getCanvasData());
    }

    flip(axis) {
        // `scaleX` / `scaleY` valent 1 ou -1: on les inverse.
        this.cropper[axis](-this.cropper.getData()[axis]);
    }

    reset() {
        this.cropper.reset();
    }

    //--------------------------------------------------------------------------
    // Découpage
    //--------------------------------------------------------------------------

    async toggleRemoveBackground(enabled) {
        this.state.removeBackground = enabled;
        this.state.isRemoving = true;
        try {
            if (enabled && !this.cutoutUrl) {
                const cutout = await removeBackground(this.sourceCanvas);
                const cutoutUrl = await toObjectUrl(cutout);
                if (this.isDestroyed) {
                    URL.revokeObjectURL(cutoutUrl);
                    return;
                }
                this.cutoutUrl = cutoutUrl;
            }
            if (this.isDestroyed) {
                return;
            }
            // Les deux photos ont la même taille: le cadre, la rotation et le zoom restent.
            this.cropper.replace(enabled ? this.cutoutUrl : this.sourceUrl, true);
            // `replace` n'avertit pas quand la nouvelle image est prête.
            await this.cropper.image.decode();
            this.schedulePreview();
        } catch (error) {
            if (this.isDestroyed) {
                return;
            }
            console.error(error);
            this.state.removeBackground = !enabled;
            this.notification.add(_t("The background could not be removed."), {
                type: "danger",
            });
        } finally {
            this.state.isRemoving = false;
        }
    }

    //--------------------------------------------------------------------------
    // Fond
    //--------------------------------------------------------------------------

    setBackground(type) {
        this.state.background = type;
        this.schedulePreview();
    }

    setColor(color) {
        this.state.color = color;
        this.setBackground("color");
    }

    setGradient(key, value) {
        this.state[key] = value;
        this.setBackground("gradient");
    }

    async onBackgroundImageChange(ev) {
        const file = ev.target.files[0];
        if (!file) {
            return;
        }
        const url = URL.createObjectURL(file);
        try {
            const image = new Image();
            image.src = url;
            await image.decode();
            this.backgroundImage = image;
            this.state.hasBackgroundImage = true;
            this.setBackground("image");
        } catch (error) {
            console.error(error);
            this.notification.add(_t("This file is not a valid image."), { type: "danger" });
        } finally {
            // L'image est décodée: le lien temporaire ne sert plus.
            URL.revokeObjectURL(url);
            ev.target.value = "";
        }
    }

    getBackground() {
        const state = this.state;
        switch (state.background) {
            case "color":
                return { type: "color", color: state.color };
            case "gradient":
                return {
                    type: "gradient",
                    from: state.gradientFrom,
                    to: state.gradientTo,
                    direction: state.direction,
                };
            case "image":
                return this.backgroundImage
                    ? { type: "image", image: this.backgroundImage }
                    : { type: "none" };
            default:
                return { type: "none" };
        }
    }

    /**
     * Groupe les mises à jour de l'aperçu: Cropper.js émet `crop` à chaque pixel déplacé.
     */
    schedulePreview() {
        if (this.previewFrame || this.isDestroyed) {
            return;
        }
        this.previewFrame = window.requestAnimationFrame(() => {
            this.previewFrame = null;
            this.updatePreview();
        });
    }

    renderResult(maxSize) {
        const cropped = this.cropper?.getCroppedCanvas({
            maxWidth: maxSize,
            maxHeight: maxSize,
            imageSmoothingQuality: "high",
        });
        if (!cropped) {
            return null;
        }
        const keepAlpha = this.keepAlpha || this.state.removeBackground;
        const background = effectiveBackground(this.getBackground(), keepAlpha);
        return { canvas: composeBackground(cropped, background), background };
    }

    updatePreview() {
        const target = this.previewRef();
        const result = this.renderResult(PREVIEW_SIZE);
        if (!target || !result) {
            return;
        }
        target.width = result.canvas.width;
        target.height = result.canvas.height;
        target.getContext("2d").drawImage(result.canvas, 0, 0);
    }

    //--------------------------------------------------------------------------
    // Enregistrement
    //--------------------------------------------------------------------------

    async onSave() {
        if (!this.state.isReady || this.state.isSaving || this.state.isRemoving) {
            return;
        }
        this.state.isSaving = true;
        const result = this.renderResult(MAX_SIZE);
        if (!result) {
            this.state.isSaving = false;
            this.notification.add(_t("Nothing to save."), { type: "warning" });
            return;
        }
        const mimetype = getOutputMimetype(result.background);
        const content = result.canvas.toDataURL(mimetype, 0.92).split(",")[1];
        let saved;
        try {
            saved = await this.props.onSave(content, mimetype);
        } finally {
            this.state.isSaving = false;
        }
        // `false` : rien n'a été enregistré, le dialogue garde les changements.
        if (saved !== false) {
            this.props.close();
        }
    }
}
