import { registry } from "@web/core/registry";
import { ScreenPage } from "@funeral_screen/screen/screen_page";

// Without a touch or a key for this long, the page asks, then goes back to the start: a
// visitor must not find the message of the previous one.
const INACTIVITY_DELAY = 90000;
const STILL_THERE_DELAY = 20000;
const THANKS_DELAY = 12000;

const ERRORS = {
    invalid: "Vérifiez votre nom et votre courriel, puis réessayez.",
    closed: "Les messages pour cette personne ne sont plus reçus ici. Adressez-vous à notre équipe.",
    busy: "Nous avons déjà reçu beaucoup de messages. Adressez-vous à notre équipe.",
    network: "Le message n'est pas parti. Réessayez dans un instant, ou adressez-vous à notre équipe.",
};

/**
 * Screen where a visitor writes a message of sympathy, with a real keyboard:
 * every step can be done without touching the screen.
 */
export class KioskScreen extends ScreenPage {
    static selector = ".o_funeral_screen_kiosk";
    dynamicContent = {
        ...this.dynamicContent,
        _document: {
            ...this.dynamicContent._document,
            "t-on-pointerdown": this.onActivity,
            "t-on-keydown": this.onActivity,
        },
        _root: { "t-on-contextmenu.prevent": () => {} },
        ".o_funeral_kiosk_people": { "t-on-click": this.onPeopleClick },
        ".o_funeral_kiosk_preset": { "t-on-click": this.onPresetClick },
        ".o_funeral_kiosk_go": { "t-on-click": this.onGoClick },
        ".o_funeral_kiosk_restart": { "t-on-click": this.restart },
        ".o_funeral_kiosk_form": { "t-on-submit.prevent": this.onSubmit },
        ".o_funeral_kiosk_field": { "t-on-input": this.updateButtons },
        "input[name='author_name']": { "t-on-keydown": this.onNameKeydown },
    };

    setup() {
        this.formEl = this.el.querySelector(".o_funeral_kiosk_form");
        this.step = "choose";
        this.people = [];
        this.signature = "";
        this.person = null;
        this.isSending = false;
        this.timer = null;
    }

    start() {
        this.showStep("choose");
        super.start();
    }

    destroy() {
        clearTimeout(this.timer);
    }

    /** Whoever is writing is not interrupted. */
    canReload() {
        return this.step === "choose" && super.canReload();
    }

    apply(answer) {
        if (!answer) {
            return;
        }
        this.people = answer.people || [];
        if (answer.disabled && this.step !== "choose") {
            this.restart();
        } else if (this.step === "choose") {
            // Whoever is writing is not interrupted.
            this.renderPeople();
        }
    }

    renderPeople() {
        this.showStage(!!this.people.length);
        const signature = JSON.stringify(this.people);
        if (signature === this.signature) {
            return;
        }
        this.signature = signature;
        const templateEl = this.el.querySelector(".o_funeral_kiosk_person_template");
        const personEls = this.people.map((person) => {
            const personEl = templateEl.content.firstElementChild.cloneNode(true);
            personEl.dataset.id = person.id;
            this.setImage(".o_funeral_kiosk_photo", person.portrait_url, personEl);
            this.setText(".o_funeral_kiosk_name", person.name, personEl);
            this.setText(".o_funeral_kiosk_years", person.years, personEl);
            return personEl;
        });
        this.el.querySelector(".o_funeral_kiosk_people").replaceChildren(...personEls);
        this.focusFirst();
    }

    showStep(step) {
        this.step = step;
        for (const stepEl of this.el.querySelectorAll(".o_funeral_kiosk_step")) {
            stepEl.classList.toggle("d-none", stepEl.dataset.step !== step);
        }
        const isWriting = step === "message" || step === "signature";
        this.toggle(".o_funeral_kiosk_form", isWriting);
        this.toggle(".o_funeral_kiosk_still_there", false);
        this.setText(".o_funeral_kiosk_error", "");
        this.updateButtons();
        this.focusFirst();
        this.onActivity();
    }

    /** Puts the keyboard on the first thing to do of the step. */
    focusFirst() {
        this.el
            .querySelector(`[data-step="${this.step}"]`)
            .querySelector(".o_funeral_kiosk_field, .o_funeral_kiosk_person, .o_funeral_kiosk_restart")
            ?.focus({ preventScroll: true });
    }

    /** Back to the start, nothing kept of what was written. */
    restart() {
        this.person = null;
        this.formEl.reset();
        document.activeElement?.blur();
        this.showStep("choose");
        this.renderPeople();
    }

    onActivity() {
        clearTimeout(this.timer);
        this.toggle(".o_funeral_kiosk_still_there", false);
        if (this.step === "thanks") {
            this.timer = this.waitForTimeout(() => this.restart(), THANKS_DELAY);
        } else if (this.step !== "choose") {
            this.timer = this.waitForTimeout(() => {
                this.toggle(".o_funeral_kiosk_still_there", true);
                this.timer = this.waitForTimeout(() => this.restart(), STILL_THERE_DELAY);
            }, INACTIVITY_DELAY);
        }
    }

    onPeopleClick(ev) {
        const id = Number(ev.target.closest(".o_funeral_kiosk_person")?.dataset.id);
        this.person = this.people.find((person) => person.id === id);
        if (this.person) {
            for (const nameEl of this.el.querySelectorAll(".o_funeral_kiosk_for")) {
                nameEl.textContent = this.person.name;
            }
            this.showStep("message");
        }
    }

    onPresetClick(ev) {
        const messageEl = this.formEl.elements.message;
        const text = ev.currentTarget.dataset.text;
        // What the visitor wrote is never replaced.
        const before = messageEl.value.trim();
        const value = before ? `${before}\n${text}` : text;
        if (value.length <= messageEl.maxLength) {
            messageEl.value = value;
            messageEl.setSelectionRange(value.length, value.length);
        }
        messageEl.focus();
        this.updateButtons();
    }

    onGoClick(ev) {
        this.showStep(ev.currentTarget.dataset.go);
    }

    /** Enter goes on to the email: only the last field sends. */
    onNameKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            this.formEl.elements.author_email.focus();
        }
    }

    updateButtons() {
        const { message, author_name } = this.formEl.elements;
        this.el.querySelector(".o_funeral_kiosk_next").disabled = !message.value.trim();
        this.el.querySelector(".o_funeral_kiosk_send").disabled =
            this.isSending || !author_name.value.trim();
    }

    async onSubmit() {
        const { message, author_name, author_email, is_private } = this.formEl.elements;
        if (this.step !== "signature" || this.isSending || !author_name.value.trim()) {
            return;
        }
        this.isSending = true;
        this.updateButtons();
        let error = "network";
        try {
            const response = await this.waitFor(
                window.fetch(this.el.dataset.messageUrl, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        case_id: this.person.id,
                        message: message.value,
                        author_name: author_name.value,
                        author_email: author_email.value,
                        is_private: is_private.checked,
                    }),
                })
            );
            const answer = await this.waitFor(response.json());
            error = answer.sent ? "" : answer.error;
        } catch {
            // No network, or an answer which is not ours: the message stays.
        }
        this.protectSyncAfterAsync(() => {
            this.isSending = false;
            this.updateButtons();
            if (this.step !== "signature") {
                return;
            }
            if (error) {
                this.setText(".o_funeral_kiosk_error", ERRORS[error] || ERRORS.network);
                return;
            }
            this.formEl.reset();
            document.activeElement?.blur();
            this.showStep("thanks");
        })();
    }
}

registry.category("public.interactions").add("funeral_screen.kiosk_screen", KioskScreen);
