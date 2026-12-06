/* Copyright (C) 2022 - Today: GRAP (http://www.grap.coop)
 * Ported to Odoo 20 (Owl 3).
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html). */

import {Component, signal, useProps} from "@odoo/owl";
import {Layout} from "@web/search/layout";
import {MapRenderer} from "./leaflet_map_renderer.esm";
import {SearchBar} from "@web/search/search_bar/search_bar";
import {standardViewProps} from "@web/views/standard_view_props";
import {useSearchBarToggler} from "@web/search/search_bar/search_bar_toggler";
import {useSetupAction} from "@web/search/action_hook";

export class MapController extends Component {
    static template = "web_view_leaflet_map.MapView";
    static components = {Layout, MapRenderer, SearchBar};
    props = useProps({...standardViewProps});
    rootRef = signal.ref();

    setup() {
        useSetupAction({rootRef: this.rootRef});
        this.searchBarToggler = useSearchBarToggler();
    }
}
