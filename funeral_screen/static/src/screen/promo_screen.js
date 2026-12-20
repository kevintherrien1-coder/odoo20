import { registry } from "@web/core/registry";
import { PromoLoop } from "@funeral_screen/screen/promo_loop";
import { ScreenPage } from "@funeral_screen/screen/screen_page";

/** Screen of the reception: loops over the promotional images. */
export class PromoScreen extends ScreenPage {
    static selector = ".o_funeral_screen_promo";

    setup() {
        this.loop = new PromoLoop(this, this.el.querySelector(".o_funeral_screen_stage"));
    }

    apply(answer) {
        if (answer) {
            const slides = answer.slides || [];
            this.showStage(!!slides.length);
            this.loop.update(slides);
        }
    }
}

registry.category("public.interactions").add("funeral_screen.promo_screen", PromoScreen);
