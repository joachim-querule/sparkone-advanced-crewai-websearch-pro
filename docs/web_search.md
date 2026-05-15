# Recherche web contrôlée — SparkOne Advanced

Cette version ajoute une recherche web activable, limitée et traçable. Elle ne remplace pas le brief client et ne donne jamais une autorisation de publication automatique.

## Objectif

La recherche web sert uniquement à enrichir certains livrables :

- analyse marché simplifiée ;
- recommandations SEO initiales ;
- lecture business prudente ;
- points de vigilance QA.

Elle ne doit pas être utilisée pour inventer des informations sur le client.

## Activation

La recherche web est désactivée par défaut.

Activation ponctuelle :

```powershell
python main.py --questionnaire-brief --enable-web-search --output-dir outputs/client-web --interactive-validation
```

Activation via `.env` :

```env
SPARKONE_ENABLE_WEB_SEARCH=true
OLLAMA_WEB_SEARCH_ENDPOINT=https://ollama.com/api/web_search
OLLAMA_API_KEY=VOTRE_CLE_API_ICI
```

Désactivation forcée même si `.env` active le web :

```powershell
python main.py --questionnaire-brief --disable-web-search
```

## Test sans appel réseau

```powershell
python main.py --brief data/client_brief_full.json --enable-web-search --web-search-dry-run --force-strategy
```

## Fichiers générés

Quand le web est activé, SparkOne génère :

- `outputs/.../web_research_report.json`
- `outputs/.../web_research_report.md`

Ces fichiers contiennent :

- les requêtes exécutées ;
- les sources récupérées ;
- les `source_id` au format `WEB-001` ;
- les règles d'utilisation données aux agents.

## Règles qualité

Les agents doivent respecter ces règles :

1. le brief client reste prioritaire ;
2. les résultats web sont des compléments à valider ;
3. les sources web ne remplacent pas la validation humaine ;
4. aucun contenu n'est publiable sans validation humaine ;
5. aucune action externe n'est effectuée ;
6. les recommandations doivent rester dans le périmètre SparkOne.

