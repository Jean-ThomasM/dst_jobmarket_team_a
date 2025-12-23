// ===== init_openstreetmap.js =====
document.addEventListener('DOMContentLoaded', () => {

    // Crée la source vectorielle pour les points des jobs
    const vectorSource = new ol.source.Vector();

    // Crée la couche vectorielle pour afficher les points
    const vectorLayer = new ol.layer.Vector({
        source: vectorSource
    });

    // Initialise la carte OpenLayers
    const map = new ol.Map({
        target: 'map', // id du div
        layers: [
            new ol.layer.Tile({
                source: new ol.source.OSM()
            }),
            vectorLayer
        ],
        view: new ol.View({
            center: ol.proj.fromLonLat([2.3522, 46.603354]), // Centre sur la France
            zoom: 6
        })
    });

    // Expose map et vectorSource pour pouvoir ajouter des points depuis select_jobs_details_from_offres.js
    window.jobMap = map;
    window.jobVectorSource = vectorSource;
});

// Fonction pour ajouter un point sur la carte
function addJobMarker(lat, lng) {
    if (!window.jobVectorSource) return;

    // Vérifie que les coordonnées sont valides
    if (isNaN(lat) || isNaN(lng)) return;

    // Crée une feature Point
    const feature = new ol.Feature({
        geometry: new ol.geom.Point(ol.proj.fromLonLat([lng, lat]))
    });

    // Applique un style au point
    feature.setStyle(new ol.style.Style({
        image: new ol.style.Circle({
            radius: 6,
            fill: new ol.style.Fill({ color: 'red' }),
            stroke: new ol.style.Stroke({ color: 'white', width: 2 })
        })
    }));

    // Ajoute la feature à la source vectorielle
    window.jobVectorSource.addFeature(feature);
}