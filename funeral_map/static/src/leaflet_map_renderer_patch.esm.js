/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

/* global L */

import {MapRenderer} from "@web_view_leaflet_map/views/leaflet_map/leaflet_map_renderer.esm";
import {_t} from "@web/core/l10n/translation";
import {patch} from "@web/core/utils/patch";

/**
 * Attributes added to the map view:
 * - field_directions: field holding a route address; the popup of each marker
 *   then ends with an "Itinéraire" link;
 * - field_alert (+ alert_label): boolean field; when set, the marker is red and
 *   the popup starts with the label;
 * - button_method + button_label (+ field_button_visible): a button at the end
 *   of the popup calls this method of the record, then the map is reloaded.
 */
patch(MapRenderer.prototype, {
    setup() {
        super.setup();
        const arch = this.props.arch;
        this.fieldDirections = arch.getAttribute("field_directions");
        this.fieldAlert = arch.getAttribute("field_alert");
        this.alertLabel = arch.getAttribute("alert_label");
        this.buttonMethod = arch.getAttribute("button_method");
        this.buttonLabel = arch.getAttribute("button_label");
        this.fieldButtonVisible = arch.getAttribute("field_button_visible");
    },

    getFields() {
        const fields = super.getFields();
        for (const name of [this.fieldDirections, this.fieldAlert, this.fieldButtonVisible]) {
            if (name && !fields.includes(name)) {
                fields.push(name);
            }
        }
        return fields;
    },

    prepareMarkerOptions(record) {
        const options = super.prepareMarkerOptions(record);
        if (this.fieldAlert && record[this.fieldAlert] && !this.fieldMarkerIconImage) {
            const pin = document.createElement("span");
            pin.className = "o_funeral_map_pin";
            options.icon = L.divIcon({
                className: "o_funeral_map_marker_alert",
                html: pin.outerHTML,
                iconSize: [26, 26],
                iconAnchor: [13, 31],
                popupAnchor: [0, -28],
            });
        }
        return options;
    },

    preparePopUpData(record) {
        const container = super.preparePopUpData(record);
        if (this.fieldAlert && record[this.fieldAlert] && this.alertLabel) {
            const alert = document.createElement("div");
            alert.className = "o_funeral_map_alert text-danger fw-bold";
            alert.textContent = this.alertLabel;
            container.prepend(alert);
        }
        const url = this.fieldDirections && record[this.fieldDirections];
        if (url && url.startsWith("https://")) {
            const link = document.createElement("a");
            link.href = url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.className = "d-inline-block mt-2";
            link.textContent = _t("Itinéraire");
            container.append(link);
        }
        const visible = !this.fieldButtonVisible || record[this.fieldButtonVisible];
        if (this.buttonMethod && visible) {
            const button = document.createElement("button");
            button.type = "button";
            button.className = "btn btn-primary btn-sm d-block mt-2 o_funeral_map_button";
            button.textContent = this.buttonLabel || this.buttonMethod;
            button.addEventListener("click", async () => {
                button.disabled = true;
                try {
                    await this.orm.call(this.props.resModel, this.buttonMethod, [[record.id]], {
                        context: this.props.context || {},
                    });
                } finally {
                    button.disabled = false;
                }
                this.leafletMap?.closePopup();
                await this.loadRecords(this.props);
                this.renderMarkers();
            });
            container.append(button);
        }
        return container;
    },
});
