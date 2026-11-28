import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";

export class ObituaryTools extends Interaction {
    static selector = ".o_funeral_tools";
    dynamicContent = {
        "[data-action='print']": { "t-on-click": this.onPrintClick },
        "[data-action='share']": { "t-on-click": this.onShareClick },
    };

    onPrintClick() {
        window.print();
    }

    async onShareClick(ev) {
        const url = new URL(ev.currentTarget.dataset.url || "", window.location.href).href;
        if (navigator.share) {
            try {
                await this.waitFor(navigator.share({ title: document.title, url }));
            } catch {
                // The visitor closed the share sheet: nothing to do.
            }
            return;
        }
        await this.waitFor(navigator.clipboard.writeText(url));
        this.services.notification.add(_t("Le lien de l'avis a été copié."), { type: "success" });
    }
}

registry.category("public.interactions").add("funeral_deceased.obituary_tools", ObituaryTools);
