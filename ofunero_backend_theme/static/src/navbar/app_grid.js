import { NavBar } from "@web/webclient/navbar/navbar";
import { patch } from "@web/core/utils/patch";

// Apps of the funeral home, shown first; every other app goes under « Outils Odoo ».
// Material symbol of the subset shipped with Odoo (class oi, data-icon).
const SALON_ICONS = {
    "funeral_room.ofunero_room_menu_root": "calendar_today",
    "ofunero_roles.menu_families_root": "family_history",
    "funeral_trust.menu_funeral_trust_root": "account_balance",
    "ofunero_roles.menu_settings_root": "settings",
};
const SALON_APPS = Object.keys(SALON_ICONS);
const DEFAULT_ICON = "/web/static/img/default_icon_app.png";

patch(NavBar.prototype, {
    get ofuneroAppGroups() {
        const apps = this.menuService.getApps();
        const salon = apps.filter((app) => SALON_APPS.includes(app.xmlid));
        const tools = apps.filter((app) => !SALON_APPS.includes(app.xmlid));
        return [
            { key: "salon", title: "Le salon", apps: salon },
            { key: "tools", title: "Outils Odoo", apps: tools },
        ].filter((group) => group.apps.length);
    },
    ofuneroIcon(app) {
        return SALON_ICONS[app.xmlid];
    },
    ofuneroHasIcon(app) {
        return app.webIconData && app.webIconData !== DEFAULT_ICON;
    },
});
