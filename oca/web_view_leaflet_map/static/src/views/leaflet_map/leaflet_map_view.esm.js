/* Copyright (C) 2022 - Today: GRAP (http://www.grap.coop)
 * @author: Sylvain LE GAL (https://twitter.com/legalsylvain)
 * Ported to Odoo 20 (Owl 3).
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html). */

import {MapController} from "./leaflet_map_controller.esm";
import {MapRenderer} from "./leaflet_map_renderer.esm";
import {_t} from "@web/core/l10n/translation";
import {registry} from "@web/core/registry";

export const leafletMapView = {
    type: "leaflet_map",
    display_name: _t("Map"),
    icon: "map",
    multiRecord: true,
    Controller: MapController,
    Renderer: MapRenderer,
    searchMenuTypes: ["filter", "favorite"],
};

registry.category("views").add("leaflet_map", leafletMapView);
