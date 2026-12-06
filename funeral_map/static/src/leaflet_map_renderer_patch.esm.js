/* License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl). */

import {MapRenderer} from "@web_view_leaflet_map/views/leaflet_map/leaflet_map_renderer.esm";
import {_t} from "@web/core/l10n/translation";
import {patch} from "@web/core/utils/patch";

/**
 * A map view can name a field holding a route address (field_directions):
 * the popup of each marker then ends with an "Itinéraire" link.
 */
patch(MapRenderer.prototype, {
    setup() {
        super.setup();
        this.fieldDirections = this.props.arch.getAttribute("field_directions");
    },

    getFields() {
        const fields = super.getFields();
        if (this.fieldDirections) {
            fields.push(this.fieldDirections);
        }
        return fields;
    },

    preparePopUpData(record) {
        const container = super.preparePopUpData(record);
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
        return container;
    },
});
