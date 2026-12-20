import { registry } from "@web/core/registry";
import { ScreenPage } from "@funeral_screen/screen/screen_page";

/** Screen at the door of a room: who is inside, and the hours. */
export class DoorScreen extends ScreenPage {
    static selector = ".o_funeral_screen_door";

    setup() {
        this.session = null;
    }

    apply(answer) {
        let session = answer ? answer.session : this.session;
        // Without network, the name does not stay after the booking.
        if (session && new Date(session.ends_at) < new Date()) {
            session = null;
        }
        this.session = session;
        const event = session?.event;
        this.setText(".o_funeral_screen_heading", session?.heading);
        this.setText(".o_funeral_screen_name", session?.name);
        this.setText(".o_funeral_screen_years", session?.years);
        this.setText(".o_funeral_screen_door_event", event?.label);
        this.setText(".o_funeral_screen_door_hours", event && `${event.day} · ${event.hours}`);
        this.setImage(".o_funeral_screen_portrait", session?.portrait_url);
        this.showStage(!!session);
    }
}

registry.category("public.interactions").add("funeral_screen.door_screen", DoorScreen);
