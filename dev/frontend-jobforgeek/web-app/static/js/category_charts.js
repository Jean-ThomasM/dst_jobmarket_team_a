/**
 * Crée tous les petits graphes pour une ville (code INSEE).
 * Un graphe par catégorie, avec :
 *  - ville (city_score)
 *  - moyenne toutes villes (avg_score)
 */
async function updateCategoryCharts(codeInsee) {
    const container = document.getElementById("category-charts");
    if (!container) return;

    container.innerHTML = "";

    if (!codeInsee) {
        container.innerHTML = "<p>Aucune ville sélectionnée.</p>";
        return;
    }

    try {
        const response = await fetch(`http://jobforgeek.local/api/city_scores_categories/${codeInsee}`);
        if (!response.ok) {
            throw new Error("HTTP " + response.status);
        }

        const payload = await response.json();
        const categories = payload.data || [];

        if (!categories.length) {
            container.innerHTML = "<p>Aucune donnée de notes pour cette ville.</p>";
            return;
        }

        categories.forEach(cat => {
            // Card
            const card = document.createElement("div");
            card.className = "chart-card";

            const title = document.createElement("h4");
            title.textContent = cat.category_label;
            card.appendChild(title);

            const canvas = document.createElement("canvas");
            card.appendChild(canvas);

            container.appendChild(card);

            // Données
            const years = cat.data.map(d => d.year);
            const cityScores = cat.data.map(d => d.city_score);
            const avgScores = cat.data.map(d => d.avg_score);

            new Chart(canvas.getContext("2d"), {
                type: "line",
                data: {
                    labels: years,
                    datasets: [
                        {
                            label: "Ville",
                            data: cityScores,
                            borderWidth: 2,
                            tension: 0.3,
                            pointRadius: 3
                        },
                        {
                            label: "Moyenne toutes villes",
                            data: avgScores,
                            borderWidth: 2,
                            tension: 0.3,
                            pointRadius: 3,
                            borderDash: [5, 5] // pour bien distinguer
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: true },
                        tooltip: {
                            callbacks: {
                                label: function (context) {
                                    const label = context.dataset.label || "";
                                    const value = context.parsed.y;
                                    if (value == null) return label;
                                    return `${label} : ${value.toFixed(2)}`;
                                }
                            }
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: { display: true, text: "Note" }
                        },
                        x: {
                            title: { display: true, text: "Année" }
                        }
                    }
                }
            });
        });

    } catch (err) {
        console.error("Erreur chargement scores catégories :", err);
        container.innerHTML = "<p>Erreur lors du chargement des notes de catégories.</p>";
    }
}