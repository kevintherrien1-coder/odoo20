import { registry } from "@web/core/registry";
import { ScreenPage } from "@funeral_screen/screen/screen_page";

/** Screen of the reception: loops over the promotional images. */
export class PromoScreen extends ScreenPage {
    static selector = ".o_funeral_screen_promo";

    setup() {
        this.slides = [];
        this.signature = "";
        this.position = 0;
        this.slideTimer = null;
    }

    destroy() {
        clearTimeout(this.slideTimer);
    }

    apply(answer) {
        if (!answer) {
            return;
        }
        const slides = answer.slides || [];
        const signature = JSON.stringify(slides);
        if (signature === this.signature) {
            return;
        }
        this.signature = signature;
        this.slides = slides;
        this.position = 0;
        this.showStage(!!slides.length);
        this.showSlide();
    }

    async showSlide() {
        clearTimeout(this.slideTimer);
        const signature = this.signature;
        const slide = this.slides[this.position];
        if (!slide) {
            return;
        }
        // The next image is loaded behind the current one, then fades in.
        const nextEl = this.el.querySelector(".o_funeral_screen_promo_image:not(.o_active)");
        let isLoaded = true;
        if (nextEl.getAttribute("src") !== slide.url) {
            nextEl.src = slide.url;
        }
        try {
            await this.waitFor(nextEl.decode());
        } catch {
            // Without network, the current image stays until the next one.
            isLoaded = false;
            nextEl.removeAttribute("src");
        }
        // The list changed while loading: it already started again.
        if (this.isDestroyed || signature !== this.signature) {
            return;
        }
        if (isLoaded) {
            this.el
                .querySelector(".o_funeral_screen_promo_image.o_active")
                ?.classList.remove("o_active");
            nextEl.classList.add("o_active");
        }
        if (this.slides.length > 1 || !isLoaded) {
            this.slideTimer = this.waitForTimeout(() => {
                this.position = (this.position + 1) % this.slides.length;
                this.showSlide();
            }, slide.duration * 1000);
        }
    }
}

registry.category("public.interactions").add("funeral_screen.promo_screen", PromoScreen);
