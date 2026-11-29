import { registry } from "@web/core/registry";
import { ImageEditorDialog } from "@partner_image_editor/image_editor/image_editor_dialog";

// Makes the editor, loaded on demand, available to the album page.
registry.category("funeral_album.editor").add("dialog", ImageEditorDialog);
