import { Interaction } from "@web/public/interaction";
import { PromoLoop } from "@funeral_screen/screen/promo_loop";

const REFRESH_DELAY = 30000;
// Seconds of the welcome before each round of promotional images.
const WELCOME_DURATION = 10;
const RELOADED_FOR_KEY = "funeral_screen.reloaded_for";

/**
 * Page of a screen, left open for days: asks the server what to show every 30
 * seconds. Without network, what is shown stays.
 */
export class ScreenPage extends Interaction {
    dynamicContent = {
        ".o_funeral_screen_fullscreen": { "t-on-click": this.onFullscreenClick },
        _document: { "t-on-visibilitychange": this.keepAwake },
    };

    start() {
        this.keepAwake();
        this.refresh();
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
        this.protectSyncAfterAsync(() => {
            if (this.isOutdated(answer) && this.canReload()) {
                window.sessionStorage.setItem(RELOADED_FOR_KEY, answer.version);
                window.location.reload();
                return;
            }
            this.applyIdle(answer);
            this.apply(answer);
        })();
        this.waitForTimeout(() => this.refresh(), REFRESH_DELAY);
    }

    /**
     * The page stays open for weeks: after an update of the server, its script
     * is the previous one. Only one reload per version, never a loop.
     */
    isOutdated(answer) {
        return (
            !!answer?.version &&
            answer.version !== this.el.dataset.version &&
            window.sessionStorage.getItem(RELOADED_FOR_KEY) !== answer.version
        );
    }

    /** A tablet would leave the full screen, which only a touch gives back. */
    canReload() {
        return !document.fullscreenElement;
    }

    /**
     * To override: shows the answer of the server.
     *
     * @param {Object|undefined} answer nothing when the server could not be reached
     */
    apply(answer) {}

    /** Fills the panel shown when there is nothing else. */
    applyIdle(answer) {
        this.setText(".o_funeral_screen_message", answer?.disabled ? "Écran désactivé." : "");
        if (answer) {
            const welcome = answer.welcome;
            this.setText(".o_funeral_screen_idle_text", welcome?.message);
            this.setImage(".o_funeral_screen_idle_logo", welcome?.logo_url);
            this.setImage(".o_funeral_screen_idle_image", welcome?.image_url);
            // The logo already says the name.
            this.toggle(".o_funeral_screen_company", !welcome?.logo_url);
        }
        // Without network, nobody knows whether the room is still free: only
        // the welcome stays.
        this.idleLoop ??= new PromoLoop(
            this,
            this.el.querySelector(".o_funeral_screen_idle"),
            WELCOME_DURATION
        );
        this.idleLoop.update(answer?.idle_slides || []);
    }

    /** Shows either the content of the screen or the idle panel. */
    showStage(isShown) {
        this.toggle(".o_funeral_screen_idle", !isShown);
        this.toggle(".o_funeral_screen_stage", isShown);
    }

    toggle(selector, isShown) {
        this.el.querySelector(selector).classList.toggle("d-none", !isShown);
    }

    setText(selector, text, rootEl = this.el) {
        rootEl.querySelector(selector).textContent = text || "";
    }

    setImage(selector, url, rootEl = this.el) {
        const imageEl = rootEl.querySelector(selector);
        if (!url) {
            imageEl.removeAttribute("src");
        } else if (imageEl.getAttribute("src") !== url) {
            imageEl.src = url;
        }
        imageEl.classList.toggle("d-none", !url);
    }
}
