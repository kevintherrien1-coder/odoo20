import { loadBundle } from "@web/core/assets";
import { _t } from "@web/core/l10n/translation";
import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

/**
 * Photos of the family album: drag them by their handle to change the order,
 * and edit one in the photo editor.
 */
export class AlbumManage extends Interaction {
    static selector = ".o_funeral_album_grid";
    dynamicContent = {
        // These buttons only work with this script.
        ".o_funeral_album_script": { "t-att-class": () => ({ "d-none": false }) },
        ".o_funeral_album_edit": { "t-on-click": this.locked(this.onEditClick, true) },
    };

    setup() {
        if (!this.el.dataset.orderUrl) {
            return;
        }
        const sortable = this.services.sortable
            .create({
                ref: () => this.el,
                elements: ".o_funeral_album_item",
                handle: ".o_funeral_album_handle",
                clone: false,
                placeholderClasses: ["opacity-25"],
                applyChangeOnDrop: true,
                onDrop: () => this.saveOrder(),
            })
            .enable();
        this.registerCleanup(sortable.cleanup);
    }

    async saveOrder() {
        const ids = [...this.el.querySelectorAll(".o_funeral_album_item")].map(
            (itemEl) => itemEl.dataset.photoId
        );
        const error = await this.waitFor(this.send(this.el.dataset.orderUrl, { ids: ids.join(",") }));
        if (error) {
            this.services.notification.add(error, { type: "danger" });
        }
    }

    async onEditClick(ev) {
        const { src, saveUrl } = ev.currentTarget.dataset;
        await this.waitFor(loadBundle("funeral_album.assets_editor"));
        this.services.dialog.add(registry.category("funeral_album.editor").get("dialog"), {
            src,
            ratio: "free",
            withBackground: false,
            onSave: (content, mimetype) => this.saveImage(saveUrl, content, mimetype),
        });
    }

    /**
     * @param {string} url
     * @param {string} content the edited picture, in base64
     * @param {string} mimetype
     * @returns {Promise<false|undefined>} false to keep the editor open
     */
    async saveImage(url, content, mimetype) {
        const bytes = Uint8Array.from(window.atob(content), (character) => character.charCodeAt(0));
        const error = await this.send(url, { image: new Blob([bytes], { type: mimetype }) });
        if (error) {
            this.services.notification.add(error, { type: "danger" });
            return false;
        }
        window.location.reload();
    }

    /**
     * @param {string} url
     * @param {Object} values
     * @returns {Promise<string|undefined>} why the change was not saved
     */
    async send(url, values) {
        const data = new FormData();
        data.append("csrf_token", this.el.dataset.csrf);
        for (const [name, value] of Object.entries(values)) {
            data.append(name, value);
        }
        try {
            const response = await window.fetch(url, { method: "POST", body: data });
            if (response.ok) {
                const result = await response.json();
                return result.ok ? undefined : result.error;
            }
        } catch {
            // Lost connection or unreadable answer: reported below.
        }
        return _t("La modification n'a pas pu être enregistrée.");
    }
}

registry.category("public.interactions").add("funeral_album.album_manage", AlbumManage);
