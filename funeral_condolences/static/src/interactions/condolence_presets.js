import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

/**
 * "Besoin d'inspiration" buttons of the condolence form: each one fills the
 * message with the text in its data-text attribute.
 */
export class CondolencePresets extends Interaction {
    static selector = ".o_funeral_condolence_form";
    dynamicContent = {
        ".o_funeral_preset": { "t-on-click": this.onPresetClick },
    };

    onPresetClick(ev) {
        const messageEl = this.el.querySelector("textarea[name='message']");
        messageEl.value = ev.currentTarget.dataset.text;
        messageEl.focus();
    }
}

registry
    .category("public.interactions")
    .add("funeral_condolences.condolence_presets", CondolencePresets);
