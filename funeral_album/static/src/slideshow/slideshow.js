import { _t } from "@web/core/l10n/translation";
import { Interaction } from "@web/public/interaction";
import { registry } from "@web/core/registry";

const SLIDE_DELAY = 6000;

/**
 * Slideshow of the album: opened from the photos of the obituary, or started
 * at once on its own page (data-autostart), for a family or a room screen.
 */
export class Slideshow extends Interaction {
    static selector = ".o_funeral_slideshow_host";
    dynamicContent = {
        _window: { "t-on-keydown": this.onKeydown },
        _body: { "t-att-class": () => ({ "overflow-hidden": this.isOpen }) },
        ".o_funeral_slideshow_script": { "t-att-class": () => ({ "d-none": false }) },
        ".o_funeral_slide_open": { "t-on-click.prevent": this.onOpenClick },
        ".o_funeral_slideshow": { "t-att-class": () => ({ "d-none": !this.isOpen }) },
        ".o_funeral_slide": {
            "t-att-class": (el) => ({ "d-none": el !== this.slideEls[this.index] }),
        },
        ".o_funeral_slideshow_previous": { "t-on-click": () => this.show(this.index - 1) },
        ".o_funeral_slideshow_next": { "t-on-click": () => this.show(this.index + 1) },
        ".o_funeral_slideshow_play": { "t-on-click": () => this.setPlaying(!this.isPlaying) },
        ".o_funeral_slideshow_play_label": {
            "t-out": () => (this.isPlaying ? _t("Pause") : _t("Lecture")),
        },
        ".o_funeral_slideshow_fullscreen": { "t-on-click": this.toggleFullscreen },
        ".o_funeral_slideshow_close": { "t-on-click": this.close },
    };

    setup() {
        this.slideEls = [...this.el.querySelectorAll(".o_funeral_slide")];
        this.stageEl = this.el.querySelector(".o_funeral_slideshow");
        this.index = 0;
        this.isOpen = "autostart" in this.el.dataset && this.slideEls.length > 0;
        this.isPlaying = false;
        this.timer = null;
        this.openerEl = null;
    }

    start() {
        if (this.isOpen) {
            this.setPlaying(true);
        }
    }

    destroy() {
        clearTimeout(this.timer);
    }

    /**
     * @param {number} index any integer: the album loops
     */
    show(index) {
        const count = this.slideEls.length;
        this.index = ((index % count) + count) % count;
        // The next photo is loaded ahead, though still hidden.
        const nextImageEl = this.slideEls[(this.index + 1) % count].querySelector("img");
        nextImageEl.loading = "eager";
        this.schedule();
    }

    setPlaying(isPlaying) {
        this.isPlaying = isPlaying;
        this.schedule();
    }

    /** Restarts the delay before the next photo, if playing. */
    schedule() {
        clearTimeout(this.timer);
        if (this.isOpen && this.isPlaying) {
            this.timer = this.waitForTimeout(() => this.show(this.index + 1), SLIDE_DELAY);
        }
    }

    onOpenClick(ev) {
        this.openerEl = ev.currentTarget;
        this.isOpen = true;
        this.isPlaying = this.openerEl.dataset.play === "1";
        this.show(Number(this.openerEl.dataset.index));
        // Focusable only once displayed.
        this.waitForAnimationFrame(() => this.stageEl.focus());
    }

    close() {
        this.isOpen = false;
        this.setPlaying(false);
        if (document.fullscreenElement) {
            document.exitFullscreen();
        }
        this.openerEl?.focus();
    }

    toggleFullscreen() {
        if (document.fullscreenElement) {
            document.exitFullscreen();
        } else {
            this.stageEl.requestFullscreen?.();
        }
    }

    onKeydown(ev) {
        if (!this.isOpen) {
            return;
        }
        if (ev.key === "ArrowRight") {
            this.show(this.index + 1);
        } else if (ev.key === "ArrowLeft") {
            this.show(this.index - 1);
        } else if (ev.key === " " && ev.target.tagName !== "BUTTON") {
            ev.preventDefault();
            this.setPlaying(!this.isPlaying);
        } else if (ev.key === "Escape" && !("autostart" in this.el.dataset)) {
            this.close();
        }
    }
}

registry.category("public.interactions").add("funeral_album.slideshow", Slideshow);
