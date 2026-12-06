/* Copyright (C) 2022 - Today: GRAP (http://www.grap.coop)
 * @author: Sylvain LE GAL (https://twitter.com/legalsylvain)
 * Ported to Odoo 20 (Owl 3); the popup is built with DOM nodes, so record
 * values are never read as HTML.
 * License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html). */

/* global L */

import {
    Component,
    onMounted,
    onWillStart,
    onWillUnmount,
    onWillUpdateProps,
    signal,
    t,
    useProps,
} from "@odoo/owl";
import {session} from "@web/session";
import {useService} from "@web/core/utils/hooks";

const DEFAULT_LIMIT = 80;

export class MapRenderer extends Component {
    static template = "web_view_leaflet_map.MapRenderer";
    props = useProps({
        arch: t.instanceOf(Element),
        resModel: t.string(),
        fields: t.object(),
        domain: t.array(),
        context: t.object(),
        limit: t.number().optional(),
    });
    mapRef = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.leafletTileUrl = session["leaflet.tile_url"];
        this.leafletCopyright = session["leaflet.copyright"];

        const arch = this.props.arch;
        const intAttr = (name, fallback) => parseInt(arch.getAttribute(name), 10) || fallback;
        this.defaultZoom = intAttr("default_zoom", 7);
        this.maxZoom = intAttr("max_zoom", 19);
        this.zoomSnap = intAttr("zoom_snap", 1);
        this.fieldLatitude = arch.getAttribute("field_latitude");
        this.fieldLongitude = arch.getAttribute("field_longitude");
        this.fieldTitle = arch.getAttribute("field_title");
        this.fieldAddress = arch.getAttribute("field_address");
        this.fieldMarkerIconImage = arch.getAttribute("field_marker_icon_image");
        this.markerIconSizeX = intAttr("marker_icon_size_x", 64);
        this.markerIconSizeY = intAttr("marker_icon_size_y", 64);
        this.markerPopupAnchorX = intAttr("marker_popup_anchor_x", 0);
        this.markerPopupAnchorY = intAttr("marker_popup_anchor_y", -32);

        this.records = [];
        this.leafletMap = null;
        this.mainLayer = null;

        onWillStart(async () => {
            await this.initDefaultPosition();
            await this.loadRecords(this.props);
        });
        onMounted(() => {
            this.initMap();
            this.renderMarkers();
        });
        onWillUpdateProps(async (nextProps) => {
            if (
                JSON.stringify(this.props.domain) !== JSON.stringify(nextProps.domain)
            ) {
                await this.loadRecords(nextProps);
                this.renderMarkers();
            }
        });
        onWillUnmount(() => {
            if (this.leafletMap) {
                this.leafletMap.remove();
            }
        });
    }

    getFields() {
        const fields = new Set(["id", "display_name"]);
        for (const name of [
            this.fieldLatitude,
            this.fieldLongitude,
            this.fieldTitle,
            this.fieldAddress,
        ]) {
            if (name) {
                fields.add(name);
            }
        }
        if (this.fieldMarkerIconImage && "date_localization" in this.props.fields) {
            fields.add("date_localization");
        }
        return [...fields];
    }

    async loadRecords(props) {
        this.records = await this.orm.searchRead(
            props.resModel,
            props.domain || [],
            this.getFields(),
            {limit: props.limit || DEFAULT_LIMIT, context: props.context || {}}
        );
    }

    async initDefaultPosition() {
        const result = await this.orm.call("res.users", "get_default_leaflet_position", [
            this.props.resModel,
        ]);
        this.hasDefaultPosition = Boolean(result.lat || result.lng);
        this.defaultLatLng = L.latLng(result.lat || 0, result.lng || 0);
    }

    initMap() {
        this.leafletMap = L.map(this.mapRef(), {zoomSnap: this.zoomSnap}).setView(
            this.defaultLatLng,
            this.hasDefaultPosition ? this.defaultZoom : 2
        );
        L.tileLayer(this.leafletTileUrl, {
            maxZoom: this.maxZoom,
            attribution: this.leafletCopyright,
        }).addTo(this.leafletMap);
    }

    renderMarkers() {
        if (!this.leafletMap) {
            return;
        }
        if (this.mainLayer) {
            this.leafletMap.removeLayer(this.mainLayer);
        }
        this.mainLayer = L.markerClusterGroup();
        this.mainLayer.on("spiderfied", (event) => {
            for (const marker of event.markers) {
                marker.getElement()?.classList.add("leaflet_marker_spiderfied");
            }
        });
        this.mainLayer.on("unspiderfied", (event) => {
            for (const marker of event.markers) {
                marker.getElement()?.classList.remove("leaflet_marker_spiderfied");
            }
        });
        for (const record of this.records) {
            const marker = this.prepareMarker(record);
            if (marker) {
                this.mainLayer.addLayer(marker);
            }
        }
        const bounds = this.mainLayer.getBounds();
        if (bounds.isValid()) {
            this.leafletMap.fitBounds(bounds.pad(0.1), {maxZoom: 15});
        }
        this.leafletMap.addLayer(this.mainLayer);
    }

    prepareMarker(record) {
        const lat = record[this.fieldLatitude];
        const lng = record[this.fieldLongitude];
        if (!lat || !lng) {
            return null;
        }
        const marker = L.marker(L.latLng(lat, lng), this.prepareMarkerOptions(record));
        marker.bindPopup(L.popup().setContent(this.preparePopUpData(record)));
        return marker;
    }

    prepareMarkerIcon(record) {
        const lastUpdate = record.date_localization || "";
        const unique = lastUpdate.replace(/[^0-9]/g, "");
        const iconUrl = `/web/image?model=${encodeURIComponent(this.props.resModel)}&id=${record.id}&field=${encodeURIComponent(this.fieldMarkerIconImage)}&unique=${unique}`;
        const triangleHeight = 10;
        const wrapper = document.createElement("div");
        const icon = document.createElement("div");
        icon.className = "leaflet_marker_icon";
        icon.style.width = `${this.markerIconSizeX}px`;
        icon.style.height = `${this.markerIconSizeY}px`;
        icon.style.backgroundImage = `url("${iconUrl}")`;
        const triangle = document.createElement("div");
        triangle.className = "leaflet_marker_triangle";
        wrapper.append(icon, triangle);
        return L.divIcon({
            className: "leaflet_marker_wrapper",
            html: wrapper.innerHTML,
            iconSize: [this.markerIconSizeX, this.markerIconSizeY + triangleHeight],
            iconAnchor: [this.markerIconSizeX / 2, this.markerIconSizeY + triangleHeight],
            popupAnchor: [this.markerPopupAnchorX, this.markerPopupAnchorY],
        });
    }

    prepareMarkerOptions(record) {
        const title = String(record[this.fieldTitle] || "");
        const result = {title, alt: title, riseOnHover: true};
        if (this.fieldMarkerIconImage) {
            result.icon = this.prepareMarkerIcon(record);
        }
        return result;
    }

    /**
     * Content of the popup of a marker: the title opens the record, the address
     * comes below, one line per line of the field.
     * @param {Object} record
     * @returns {HTMLElement}
     */
    preparePopUpData(record) {
        const container = document.createElement("div");
        container.className = "o_leaflet_popup";
        const title = document.createElement("a");
        title.href = "#";
        title.className = "o_map_selector fw-bold";
        title.textContent = record[this.fieldTitle] || record.display_name || "";
        title.addEventListener("click", (ev) => {
            ev.preventDefault();
            this.onClickLeafletPopup(record);
        });
        container.append(title);
        const address = record[this.fieldAddress];
        if (address) {
            for (const line of String(address).split("\n")) {
                const div = document.createElement("div");
                div.textContent = line;
                container.append(div);
            }
        }
        return container;
    }

    onClickLeafletPopup(record) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: this.props.resModel,
            res_id: record.id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}
