import { _t } from "@web/core/l10n/translation";
import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

/**
 * Upload of the family album: sends the chosen photos one at a time, so that a
 * large selection from a phone fits in the server limits and shows its
 * progress. Without this script, the form sends them all at once.
 */
export class AlbumUpload extends Interaction {
    static selector = ".o_funeral_album_upload";
    dynamicContent = {
        _root: { "t-on-submit.prevent": this.locked(this.onSubmit, true) },
        "input[type='file']": { "t-on-change": this.onChange },
    };

    /**
     * Says how many photos are chosen, on the guided screen.
     */
    onChange() {
        const chosenEl = this.el.querySelector(".o_funeral_album_chosen");
        if (!chosenEl) {
            return;
        }
        const count = this.el.querySelector("input[type='file']").files.length;
        chosenEl.textContent = count
            ? _t("%s photo(s) choisie(s).", count)
            : "";
    }

    async onSubmit() {
        const files = [...this.el.querySelector("input[type='file']").files];
        const maxSize = Number(this.el.dataset.maxSize);
        const progressEl = this.el.querySelector(".o_funeral_album_progress");
        const errors = [];
        for (const [index, file] of files.entries()) {
            progressEl.textContent = _t("Envoi de la photo %(current)s sur %(total)s...", {
                current: index + 1,
                total: files.length,
            });
            if (file.size > maxSize) {
                errors.push(_t("%s : la photo est trop lourde.", file.name));
                continue;
            }
            errors.push(...(await this.waitFor(this.sendPhoto(file))));
        }
        this.protectSyncAfterAsync(() => this.showResult(progressEl, errors))();
    }

    /**
     * @param {File} file
     * @returns {Promise<string[]>} the reasons why the photo was refused
     */
    async sendPhoto(file) {
        const data = new FormData();
        data.append("csrf_token", this.el.querySelector("input[name='csrf_token']").value);
        data.append("ajax", "1");
        data.append("photos", file);
        try {
            const response = await window.fetch(this.el.action, { method: "POST", body: data });
            if (response.ok) {
                return (await response.json()).errors;
            }
        } catch {
            // Lost connection or unreadable answer: reported below.
        }
        return [_t("%s : l'envoi a échoué.", file.name)];
    }

    showResult(progressEl, errors) {
        if (!errors.length) {
            if (this.el.dataset.doneUrl) {
                window.location.assign(this.el.dataset.doneUrl);
            } else {
                window.location.reload();
            }
            return;
        }
        progressEl.replaceChildren();
        for (const error of errors) {
            const lineEl = document.createElement("div");
            lineEl.className = "alert alert-warning py-1 mb-1";
            lineEl.textContent = error;
            progressEl.append(lineEl);
        }
        const linkEl = document.createElement("a");
        linkEl.href = window.location.pathname;
        linkEl.textContent = _t("Afficher les photos ajoutées");
        progressEl.append(linkEl);
    }
}

registry.category("public.interactions").add("funeral_album.album_upload", AlbumUpload);
