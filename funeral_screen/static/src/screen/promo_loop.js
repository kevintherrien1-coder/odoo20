/** Loops over the promotional images, which fade one into the other. */
export class PromoLoop {
    /**
     * @param {Interaction} page
     * @param {Element} rootEl holds the two images
     * @param {number} [pause] seconds without image before each round
     */
    constructor(page, rootEl, pause = 0) {
        this.page = page;
        this.imageEls = [...rootEl.querySelectorAll(":scope > .o_funeral_screen_promo_image")];
        this.pause = pause;
        this.steps = [];
        this.signature = "[]";
        this.position = 0;
        this.timer = null;
    }

    /** Starts again when the images changed; no image stops the loop. */
    update(slides) {
        const signature = JSON.stringify(slides);
        if (signature === this.signature) {
            return;
        }
        this.signature = signature;
        this.steps = this.pause && slides.length ? [{ duration: this.pause }, ...slides] : slides;
        this.position = 0;
        clearTimeout(this.timer);
        if (slides.length) {
            this.show();
        } else {
            for (const imageEl of this.imageEls) {
                imageEl.classList.remove("o_active");
                imageEl.removeAttribute("src");
            }
        }
    }

    async show() {
        const signature = this.signature;
        const step = this.steps[this.position];
        let isLoaded = true;
        // The next image is loaded behind the current one, then fades in.
        const nextEl = step.url && this.imageEls.find((el) => !el.classList.contains("o_active"));
        if (nextEl) {
            if (nextEl.getAttribute("src") !== step.url) {
                nextEl.src = step.url;
            }
            try {
                await this.page.waitFor(nextEl.decode());
            } catch {
                // Without network, the current image stays until the next one.
                isLoaded = false;
            }
            // The list changed while loading: it already started again.
            if (this.page.isDestroyed || signature !== this.signature) {
                return;
            }
            if (!isLoaded) {
                nextEl.removeAttribute("src");
            }
        }
        if (isLoaded) {
            for (const imageEl of this.imageEls) {
                imageEl.classList.toggle("o_active", imageEl === nextEl);
            }
        }
        if (this.steps.length > 1 || !isLoaded) {
            this.timer = this.page.waitForTimeout(() => {
                this.position = (this.position + 1) % this.steps.length;
                this.show();
            }, step.duration * 1000);
        }
    }
}
