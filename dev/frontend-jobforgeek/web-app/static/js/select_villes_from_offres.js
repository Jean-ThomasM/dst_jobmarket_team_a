document.addEventListener("DOMContentLoaded", async () => {
    const selectVille = document.querySelector("select[name='ville_std']"); // slectionne <select name="ville_std"> dans le html
    
    try {
        const response = await fetch("http://jobforgeek.local/api/get_villes");
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        
        const data = await response.json();
        
        if (data.villes && Array.isArray(data.villes)) {
            data.villes.forEach(ville => {
                const option = document.createElement("option");
                option.value = ville;       // créer l'option value de la balise <option value="xxxx">...</option>
                option.textContent = ville; // créer le contenu de la balise <option value="xxxx">contenu</option>
                selectVille.appendChild(option); // rajouter au select pour chaque ville trouvée <option value="xxxx">...</option>
            });
        } else {
            console.warn("Aucune ville trouvée ou format inattendu :", data);
        }
        
    } catch (error) {
        console.error("Erreur lors de la récupération des villes :", error);
        // Optionnel : ajouter un message à l'utilisateur
        const option = document.createElement("option");
        option.value = "default";
        option.textContent = "Impossible de charger les villes";
        selectVille.appendChild(option);
    }
});