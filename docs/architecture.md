# Architecture SparkOne Advanced

SparkOne Advanced est organisé autour d'un orchestrateur principal (`main.py`) et de plusieurs crews spécialisés.

## Principe

- `main.py` charge le brief, l'environnement et les règles métier.
- Le Brief Intelligence Crew transforme le brief brut en données exploitables.
- Le Chef de Projet IA prend une décision de lancement stratégique selon le score du brief.
- Le Marketing Strategy Crew produit les recommandations marketing.
- Le Business Viability Crew produit une lecture business prudente.
- Le Validation & Quality Crew contrôle la qualité et prépare la validation humaine.
- Les outputs sont écrits en JSON et Markdown.

## Pourquoi multi-crews ?

Une seule liste d'agents ne montre pas une vraie orchestration. Ici, chaque crew a un rôle métier clair : préparation, stratégie, viabilité, contrôle. Cette séparation rend l'architecture plus crédible pour un futur SaaS GleamGen.
