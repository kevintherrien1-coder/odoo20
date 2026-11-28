import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { ContactImageField, contactImageField } from "@web/views/fields/contact_image/contact_image_field";
import { ImageEditorDialog } from "./image_editor_dialog";

/**
 * Photo d'un contact avec un bouton d'édition (recadrage, fond, découpage).
 * Hérite de `contact_image` pour garder le rendu de la fiche contact.
 */
export class ImageEditorField extends ContactImageField {
    static template = "partner_image_editor.ImageEditorField";

    setup() {
        super.setup();
        this.dialog = useService("dialog");
    }

    canEdit() {
        return Boolean(this.containsValidImage);
    }

    onEdit() {
        this.dialog.add(ImageEditorDialog, {
            // Toujours la pleine résolution, jamais l'aperçu `avatar_128`.
            src: this.getUrl(this.props.name),
            onSave: this.onEditorSave.bind(this),
        });
    }

    async onEditorSave(content, mimetype) {
        this.state.isValid = true;
        const extension = mimetype === "image/png" ? "png" : "jpg";
        await this.props.record.update({
            [this.props.name]: { filename: `photo.${extension}`, content },
        });
    }
}

export const imageEditorField = {
    ...contactImageField,
    component: ImageEditorField,
    displayName: "Image editor",
};

registry.category("fields").add("image_editor", imageEditorField);
