// =============================
// Gestion du polygone de commune
// =============================

// Nouvelle source vectorielle pour les polygones
window.cityPolygonSource = new ol.source.Vector();

window.cityPolygonLayer = new ol.layer.Vector({
    source: window.cityPolygonSource,
    style: new ol.style.Style({
        stroke: new ol.style.Stroke({
            color: 'rgba(255,0,0,0.9)',
            width: 2
        }),
        fill: new ol.style.Fill({
            color: 'rgba(255,0,0,0.15)'
        })
    })
});

// Ajout de la couche à la carte quand elle existe
document.addEventListener("DOMContentLoaded", () => {
    if (window.jobMap) {
        window.jobMap.addLayer(window.cityPolygonLayer);
    }
});

/**
 * Récupère et dessine le polygone de la ville correspondant à un code INSEE
 */
window.drawCityPolygon = function (codeInsee) {
    if (!codeInsee) {
        console.warn("drawCityPolygon : pas de code INSEE");
        return;
    }

    fetch(`/api/city_polygon/${codeInsee}`)
        .then(resp => resp.json())
        .then(json => {
            if (!json.coords || !Array.isArray(json.coords)) {
                console.warn("Polygone vide pour", codeInsee);
                return;
            }

            // Nettoyer le précédent
            window.cityPolygonSource.clear();

            // Passage [lat, lon] -> [lon, lat]
            const lonlat = json.coords.map(([lat, lon]) => [lon, lat]);

            // Création du polygone
            const poly = new ol.geom.Polygon([lonlat]);
            poly.transform("EPSG:4326", "EPSG:3857");

            const feature = new ol.Feature(poly);
            window.cityPolygonSource.addFeature(feature);

            // Recentrer proprement la carte
            const extent = window.cityPolygonSource.getExtent();
            window.jobMap.getView().fit(extent, {
                padding: [40, 40, 40, 40],
                maxZoom: 13
            });
        })
        .catch(err => {
            console.error("Erreur drawCityPolygon :", err);
        });
};
