# Script de démonstration — SparkOne Advanced

## 1. Introduction

"SparkOne Advanced est un prototype CrewAI qui simule un mini-système de diagnostic marketing pour TPE et indépendants."

## 2. Montrer le brief

Ouvrir `data/client_brief_full.json` et montrer les 11 sections.

## 3. Lancer la commande

```powershell
python main.py --brief data/client_brief_full.json --interactive-validation
```

## 4. Expliquer les crews

- Brief Intelligence Crew : vérifie si le brief est exploitable.
- Marketing Strategy Crew : produit la stratégie.
- Business Viability Crew : vérifie la cohérence business.
- Validation & Quality Crew : contrôle qualité et validation humaine.

## 5. Montrer les outputs

- `outputs/sparkone_advanced_report.md`
- `outputs/sparkone_advanced_report.json`
- `outputs/qa_report.json`
- `outputs/human_validation.json`
- `outputs/sparkmemory_client.json`

## 6. Conclusion

"Le prototype ne cherche pas à remplacer un humain. Il prépare un dossier structuré et contrôlé, puis impose une validation humaine avant usage."
