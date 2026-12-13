import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

const REFRESH_DELAY = 30000;
const SLIDE_DELAY = 8000;

/**
 * Screen of a room, left open for days: asks the server what to show, then
 * loops over a welcome panel and the photos of the album. Without network, the
 * current slideshow goes on until the end of its booking.
 */
export class RoomScreen extends Interaction {
    static selector = ".o_funeral_screen";
    dynamicContent = {
        ".o_funeral_screen_fullscreen": { "t-on-click": this.onFullscreenClick },
        _document: { "t-on-visibilitychange": this.keepAwake },
    };

    setup() {
        this.session = null;
        this.signature = "";
        // 0 is the welcome panel, then one position per photo.
        this.position = 0;
        this.slideTimer = null;
    }

    start() {
        this.keepAwake();
        this.refresh();
    }

    destroy() {
        clearTimeout(this.slideTimer);
    }

    /** Asks the browser not to turn the screen off; needs HTTPS. */
    async keepAwake() {
        if (document.visibilityState === "visible") {
            try {
                await navigator.wakeLock?.request("screen");
            } catch {
                // Refused by the device: its own settings apply.
            }
        }
    }

    onFullscreenClick() {
        document.documentElement.requestFullscreen?.();
    }

    async refresh() {
        let answer;
        try {
            const response = await this.waitFor(
                window.fetch(this.el.dataset.stateUrl, { cache: "no-store" })
            );
            if (response.status === 404) {
                answer = { session: null, disabled: true };
            } else if (response.ok) {
                answer = await this.waitFor(response.json());
            }
        } catch {
            // No network: tried again at the next refresh.
        }
        this.protectSyncAfterAsync(() => this.apply(answer))();
        this.waitForTimeout(() => this.refresh(), REFRESH_DELAY);
    }

    /**
     * @param {{session: Object|null, disabled?: boolean}|undefined} answer
     *      nothing when the server could not be reached
     */
    apply(answer) {
        let session = answer ? answer.session : this.session;
        if (session && new Date(session.ends_at) < new Date()) {
            session = null;
        }
        this.el.querySelector(".o_funeral_screen_message").textContent = answer?.disabled
            ? "Écran désactivé."
            : "";
        // The end of the booking moves without restarting the slideshow.
        const signature = session ? JSON.stringify({ ...session, ends_at: "" }) : "";
        this.session = session;
        if (signature === this.signature) {
            return;
        }
        this.signature = signature;
        this.position = 0;
        clearTimeout(this.slideTimer);
        this.el.querySelector(".o_funeral_screen_idle").classList.toggle("d-none", !!session);
        this.el.querySelector(".o_funeral_screen_stage").classList.toggle("d-none", !session);
        if (session) {
            this.showWelcome();
        } else {
            // Nothing of the previous booking stays in the page.
            this.fill(null);
        }
    }

    fill(session) {
        const setText = (selector, text) => (this.el.querySelector(selector).textContent = text || "");
        setText(".o_funeral_screen_heading", session?.heading);
        setText(".o_funeral_screen_name", session?.name);
        setText(".o_funeral_screen_years", session?.years);
        this.setImage(".o_funeral_screen_portrait", session?.portrait_url);
        setText(".o_funeral_screen_request_text", session?.request_text);
        this.setImage(".o_funeral_screen_request_qr", session?.request_qr_url);
        this.el
            .querySelector(".o_funeral_screen_request")
            .classList.toggle("d-none", !session?.request_qr_url);
        if (!session) {
            setText(".o_funeral_screen_caption", "");
            this.setImage(".o_funeral_screen_image", "");
        }
    }

    setImage(selector, url) {
        const imageEl = this.el.querySelector(selector);
        if (url) {
            imageEl.src = url;
        } else {
            imageEl.removeAttribute("src");
        }
        imageEl.classList.toggle("d-none", !url);
    }

    showWelcome() {
        this.fill(this.session);
        this.showSlide();
    }

    showSlide() {
        const slides = this.session.slides;
        const slide = this.position ? slides[this.position - 1] : null;
        this.el.querySelector(".o_funeral_screen_welcome").classList.toggle("d-none", !!slide);
        this.el.querySelector(".o_funeral_screen_photo").classList.toggle("d-none", !slide);
        // Smaller over the photos, so that it hides little of them.
        this.el
            .querySelector(".o_funeral_screen_request")
            .classList.toggle("o_funeral_screen_request_small", !!slide);
        if (slide) {
            this.setImage(".o_funeral_screen_image", slide.url);
            this.el.querySelector(".o_funeral_screen_caption").textContent = slide.caption;
        }
        // The next photo is loaded ahead.
        const next = slides[this.position % slides.length];
        if (next) {
            new window.Image().src = next.url;
        }
        this.slideTimer = this.waitForTimeout(() => {
            if (this.session) {
                this.position = (this.position + 1) % (this.session.slides.length + 1);
                this.showSlide();
            }
        }, SLIDE_DELAY);
    }
}

registry.category("public.interactions").add("funeral_screen.room_screen", RoomScreen);
