import { registry } from "@web/core/registry";
import { ScreenPage } from "@funeral_screen/screen/screen_page";

// Cards are stacked on a vertical screen: four would be too low for three events.
const PEOPLE_PER_PAGE = 4;
const PEOPLE_PER_PAGE_PORTRAIT = 3;
const EVENTS_PER_CARD = 3;
const PAGE_DELAY = 15000;

/** Screen of the services to come: a few people at a time, page after page. */
export class UpcomingScreen extends ScreenPage {
    static selector = ".o_funeral_screen_upcoming";

    setup() {
        this.people = [];
        this.signature = "";
        this.page = 0;
        this.pageTimer = null;
    }

    destroy() {
        clearTimeout(this.pageTimer);
    }

    apply(answer) {
        if (!answer) {
            return;
        }
        const people = answer.people || [];
        this.setText(".o_funeral_screen_today", answer.today);
        const signature = JSON.stringify(people);
        if (signature === this.signature) {
            return;
        }
        this.signature = signature;
        this.people = people.flatMap((person) => this.splitEvents(person));
        this.page = 0;
        this.showStage(!!people.length);
        this.showPage();
    }

    /** A person with many events gets a second card, so that none is cut off. */
    splitEvents(person) {
        const cards = [];
        for (let start = 0; start < person.events.length; start += EVENTS_PER_CARD) {
            cards.push({
                ...person,
                events: person.events.slice(start, start + EVENTS_PER_CARD),
            });
        }
        return cards;
    }

    showPage() {
        clearTimeout(this.pageTimer);
        const perPage = window.matchMedia("(orientation: portrait)").matches
            ? PEOPLE_PER_PAGE_PORTRAIT
            : PEOPLE_PER_PAGE;
        const pages = Math.ceil(this.people.length / perPage);
        const start = this.page * perPage;
        const people = this.people.slice(start, start + perPage);
        this.el
            .querySelector(".o_funeral_screen_people")
            .replaceChildren(...people.map((person) => this.renderPerson(person)));
        this.setText(".o_funeral_screen_page", pages > 1 ? `${this.page + 1} / ${pages}` : "");
        if (pages > 1) {
            this.pageTimer = this.waitForTimeout(() => {
                this.page = (this.page + 1) % pages;
                this.showPage();
            }, PAGE_DELAY);
        }
    }

    renderPerson(person) {
        const personEl = this.cloneTemplate(".o_funeral_screen_person_template");
        this.setImage(".o_funeral_screen_person_photo", person.portrait_url, personEl);
        this.setText(".o_funeral_screen_person_name", person.name, personEl);
        this.setText(".o_funeral_screen_person_years", person.years, personEl);
        const eventEls = person.events.map((event) => {
            const eventEl = this.cloneTemplate(".o_funeral_screen_event_template");
            this.setText(".o_funeral_screen_event_day", `${event.day} · ${event.hours}`, eventEl);
            this.setText(
                ".o_funeral_screen_event_place",
                [event.label, event.place].filter(Boolean).join(" · "),
                eventEl
            );
            return eventEl;
        });
        personEl.querySelector(".o_funeral_screen_events").replaceChildren(...eventEls);
        return personEl;
    }

    cloneTemplate(selector) {
        return this.el.querySelector(selector).content.firstElementChild.cloneNode(true);
    }
}

registry.category("public.interactions").add("funeral_screen.upcoming_screen", UpcomingScreen);
