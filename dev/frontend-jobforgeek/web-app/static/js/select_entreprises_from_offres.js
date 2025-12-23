document.addEventListener("DOMContentLoaded", async () => {
    const selectEntreprise = document.querySelector("select[name='entreprise_nom']"); // slectionne <select name="entreprise_nom"> dans le html
    
    try {
        const response = await fetch("http://jobforgeek.local/api/get_entreprises");
        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        
        const data = await response.json();
        
        if (data.entreprises && Array.isArray(data.entreprises)) {
            data.entreprises.forEach(entreprise => {
                const option = document.createElement("option");
                option.value = entreprise;       // créer l'option value de la balise <option value="xxxx">...</option>
                option.textContent = entreprise; // créer le contenu de la balise <option value="xxxx">contenu</option>
                selectEntreprise.appendChild(option); // rajouter au select pour chaque entreprise trouvée <option value="xxxx">...</option>
            });
        } else {
            console.warn("Aucune entreprise trouvée ou format inattendu :", data);
        }
        
    } catch (error) {
        console.error("Erreur lors de la récupération des entreprises :", error);
        // Optionnel : ajouter un message à l'utilisateur
        const option = document.createElement("option");
        option.value = "default";
        option.textContent = "Impossible de charger les entreprises";
        selectEntreprise.appendChild(option);
    }
});