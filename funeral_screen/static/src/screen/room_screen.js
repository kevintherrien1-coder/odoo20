import { registry } from "@web/core/registry";
import { ScreenPage } from "@funeral_screen/screen/screen_page";

const SLIDE_DELAY = 8000;

/**
 * Screen of a room: loops over a welcome panel and the photos of the album. Without network, the
 * current slideshow goes on until the end of its booking.
 */
export class RoomScreen extends ScreenPage {
    static selector = ".o_funeral_screen_album";

    setup() {
        this.session = null;
        this.signature = "";
        // 0 is the welcome panel, then one position per photo.
        this.position = 0;
        this.slideTimer = null;
    }

    destroy() {
        clearTimeout(this.slideTimer);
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
        // The end of the booking moves without restarting the slideshow.
        const signature = session ? JSON.stringify({ ...session, ends_at: "" }) : "";
        this.session = session;
        if (signature === this.signature) {
            return;
        }
        this.signature = signature;
        this.position = 0;
        clearTimeout(this.slideTimer);
        this.showStage(!!session);
        if (session) {
            this.showWelcome();
        } else {
            // Nothing of the previous booking stays in the page.
            this.fill(null);
        }
    }

    fill(session) {
        this.setText(".o_funeral_screen_heading", session?.heading);
        this.setText(".o_funeral_screen_name", session?.name);
        this.setText(".o_funeral_screen_years", session?.years);
        this.setImage(".o_funeral_screen_portrait", session?.portrait_url);
        this.setText(".o_funeral_screen_request_text", session?.request_text);
        this.setImage(".o_funeral_screen_request_qr", session?.request_qr_url);
        this.el
            .querySelector(".o_funeral_screen_request")
            .classList.toggle("d-none", !session?.request_qr_url);
        if (!session) {
            this.setText(".o_funeral_screen_caption", "");
            this.setImage(".o_funeral_screen_image", "");
        }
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
