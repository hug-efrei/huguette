# Huguette — Bibliothécaire Numérique

Interface web pixel art (style Pokémon FireRed) pour rechercher et acquérir des ebooks. Relie **Prowlarr** (indexeurs torrents) à **qBittorrent** et envoie les ouvrages téléchargés au Book Dock de **BookOrbit**.

![Stack](https://img.shields.io/badge/stack-FastAPI%20%2B%20vanilla%20JS-c63a3a)
![Docker](https://img.shields.io/badge/deploy-Docker-2496ed)

---

## Sommaire

- [Prérequis](#prérequis)
- [Configuration](#configuration)
- [Installation — image Docker pré-construite](#installation--image-docker-pré-construite-recommandée)
- [Installation — Docker depuis le repo](#installation--docker-depuis-le-repo)
- [Installation — Python local](#installation--python-local-sans-docker)
- [Installation — systemd](#installation--systemd-production-sans-docker)
- [Script post-téléchargement (BookOrbit)](#script-post-téléchargement-bookorbit)
- [Mise à jour](#mise-à-jour)
- [Commandes utiles](#commandes-utiles)
- [Workflow de développement](#workflow-de-développement)
- [Architecture](#architecture)

---

## Prérequis

- Une instance **Prowlarr** accessible avec une clé API et au moins un indexeur ebook
- Une instance **qBittorrent** (Web UI activée)
- Une instance **BookOrbit** avec un compte de service dédié (permission "Book Dock" — voir la section script post-téléchargement)
- Optionnel : une clé API **C411**, pour l'onglet « Coups de cœur »
- Pour Docker : `docker` ≥ 24 et `docker compose` v2
- Pour le local : Python ≥ 3.11

---

## Configuration

Le projet se configure via un fichier `.env`. Copier le modèle :

```bash
cp .env.example .env
```

Variables disponibles :

| Variable | Description | Défaut |
|---|---|---|
| `PROWLARR_URL` | URL de Prowlarr | `http://192.168.1.25:9696` |
| `PROWLARR_API_KEY` | Clé API Prowlarr | _(vide — obligatoire)_ |
| `QBIT_URL` | URL de qBittorrent | `http://192.168.1.20:8080` |
| `QBIT_USERNAME` | Login qBittorrent | _(vide — obligatoire)_ |
| `QBIT_PASSWORD` | Mot de passe qBittorrent | _(vide — obligatoire)_ |
| `LIBRARY_URL` | Adresse de [Joseph](https://github.com/hug-efrei/joseph), où les lecteurs récupèrent leurs livres (optionnel) | _(vide — boutons « LIBRAIRIE » et « VOIR » masqués)_ |
| `C411_API_KEY` | Clé API C411, active l'onglet « Coups de cœur » (optionnel) | _(vide — onglet masqué)_ |
| `BOOKORBIT_URL` / `BOOKORBIT_USER` / `BOOKORBIT_PASSWORD` | Compte de service BookOrbit avec accès lecture à la bibliothèque, pour personnaliser les suggestions (optionnel) | _(vide — classement général seul)_ |
| `DATA_DIR` | Cache du classement, des couvertures et des demandes (volume `huguette-data` avec Docker) | `data` |

### Recherche et suivi

- **Recherche** : les éditions d'un même livre sont regroupées, avec couverture et résumé d'Apple Books. Les livres déjà en rayon ou déjà demandés sont signalés.
- **Emprunt** : après « EMPRUNTER », la fiche reste ouverte et suit le livre (demandé, reçu, prêt), en général en 30 secondes. Quand il est prêt, « RECUPERER LE LIVRE » l'ouvre dans Joseph, où le lecteur le télécharge. BookOrbit range les livres et Joseph les présente aux lecteurs.
- **Demandes** : toutes les demandes et leur étape. Celles faites sur l'appareil passent en premier ; le navigateur les retient (`localStorage`, pas de compte) et une pastille signale un livre prêt.

Le repère « en rayon » et le suivi jusqu'à BookOrbit demandent les réglages `BOOKORBIT_*`. Sans clé C411, seules les fiches trouvées directement chez Apple habillent la recherche.

### Onglet « Coups de cœur »

Une tâche de fond relève chaque jour les livres français les plus téléchargés sur C411, ainsi que ceux des auteurs déjà en bibliothèque. Chaque livre est complété via Apple Books (couverture, résumé, note, genre) ; le premier remplissage prend 30 à 45 minutes, limité par le quota d'Apple.

- **Pour vous** : popularité, auteurs déjà en rayon et genres dominants de la bibliothèque BookOrbit. Les livres déjà possédés ou demandés sont retirés.
- **Les plus demandés** : classement général, avec un repère sur les livres déjà en rayon.

Les petits fichiers accumulés pour les points de seed faussent le classement brut de C411 : `popular.demand()` les corrige. Intégrales et packs sont écartés.

---

## Installation — image Docker pré-construite (recommandée)

Aucun clone nécessaire. L'image est publiée publiquement sur GHCR (`ghcr.io/hug-efrei/huguette`).

```bash
# 1. Récupérer le compose et le .env d'exemple
mkdir -p ~/huguette && cd ~/huguette
curl -fsSLO https://raw.githubusercontent.com/hug-efrei/huguette/main/docker-compose.yml
curl -fsSL  https://raw.githubusercontent.com/hug-efrei/huguette/main/.env.example -o .env

# 2. Éditer .env avec tes vraies valeurs
$EDITOR .env

# 3. Lancer
docker compose pull
docker compose up -d
```

L'interface sera accessible sur **http://\<host\>:8000**.

---

## Installation — Docker depuis le repo

```bash
git clone https://github.com/hug-efrei/huguette.git
cd huguette
cp .env.example .env
$EDITOR .env

# Build local + lancement
docker compose up -d --build
```

---

## Installation — Python local (sans Docker)

```bash
git clone https://github.com/hug-efrei/huguette.git
cd huguette
cp .env.example .env
$EDITOR .env

python3 -m venv .venv
source .venv/bin/activate          # bash/zsh
# source .venv/bin/activate.fish   # fish

pip install -r requirements.txt

uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## Installation — systemd (production sans Docker)

Idéal pour un déploiement natif dans un LXC dédié.

### Installeur automatique (recommandé)

```bash
# en root, dans le LXC
bash <(curl -fsSL https://raw.githubusercontent.com/hug-efrei/huguette/main/install.sh)
```

Sans variables d'environnement, le script demande interactivement `PROWLARR_URL`, `PROWLARR_API_KEY`, `QBIT_URL`, `QBIT_USERNAME`, `QBIT_PASSWORD`. Il installe Python/venv si besoin, crée un utilisateur système `huguette` dédié, installe les dépendances, écrit `/opt/huguette/.env` (permissions 600) et le service systemd, puis démarre. Relancer le script met à jour une installation existante en gardant sa configuration (dernière version de `main`, dépendances, redémarrage). Les réglages optionnels se passent en variables d'environnement ou s'ajoutent ensuite dans `.env`.

### Installation manuelle

```bash
# 1. Cloner et préparer
sudo git clone https://github.com/hug-efrei/huguette.git /opt/huguette
sudo useradd --system --home /opt/huguette --shell /usr/sbin/nologin huguette
sudo chown -R huguette:huguette /opt/huguette

# 2. Créer le venv et installer les deps
sudo -u huguette python3 -m venv /opt/huguette/.venv
sudo -u huguette /opt/huguette/.venv/bin/pip install -r /opt/huguette/requirements.txt

# 3. Configurer
sudo -u huguette cp /opt/huguette/.env.example /opt/huguette/.env
sudo -u huguette $EDITOR /opt/huguette/.env

# 4. Installer le service
sudo cp /opt/huguette/deploy/huguette.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now huguette
sudo systemctl status huguette
```

---

## Script post-téléchargement (BookOrbit)

Le script `scripts/post-download.sh` est appelé automatiquement par qBittorrent à la fin de chaque téléchargement. Il envoie les fichiers ebooks (epub, pdf, mobi, cbz, cbr, azw3) de la catégorie `huguette` au **Book Dock** de BookOrbit via son API (authentification par session, pas de partage de filesystem requis entre les machines), tout en laissant le torrent en seed.

Par défaut, un fichier envoyé au Book Dock reste **en attente de validation** dans BookOrbit (métadonnées auto-récupérées, finalisation manuelle dans l'UI). Pour un pipeline entièrement automatique, active `book_dock_auto_finalize_enabled` dans les réglages de BookOrbit avec une bibliothèque/dossier cible et un seuil de confiance.

### 1. Créer un compte de service dédié dans BookOrbit

Dans BookOrbit (Réglages > Utilisateurs), crée un utilisateur avec la seule permission **Book Dock** — jamais le compte principal. Pour personnaliser l'onglet « Coups de cœur » avec ce même compte, donne-lui aussi l'accès en lecture à la bibliothèque. Renseigne son mot de passe dans la configuration du script (étape suivante).

### 2. Déployer le script sur la machine qBittorrent

```bash
scp scripts/post-download.sh user@<ip-qbittorrent>:/opt/huguette-post-download.sh
ssh user@<ip-qbittorrent> chmod +x /opt/huguette-post-download.sh
```

### 3. Configurer le script

Créer `/opt/huguette-post-download.env` à côté du script, lisible par le seul utilisateur de qBittorrent (`chmod 600`) :

```bash
BOOKORBIT_URL=http://192.168.1.24:3000   # URL de BookOrbit
BOOKORBIT_USER=huguette                  # compte de service (permission Book Dock)
BOOKORBIT_PASSWORD='xxxxx'
# Facultatif : alerte Telegram quand un livre n'arrive pas
TELEGRAM_BOT_TOKEN=xxxxx
TELEGRAM_CHAT_ID=xxxxx
```

Si BookOrbit ne répond pas, le script fait 5 essais répartis sur une quarantaine de minutes. En cas d'échec définitif, ou si le téléchargement ne contient aucun livre lisible, il l'écrit dans son journal et envoie l'alerte.

### 4. Configurer qBittorrent

Dans **qBittorrent → Outils → Options → Téléchargements**, activer :

> ☑ Exécuter un programme externe à la fin d'un torrent

Renseigner la commande suivante :

```
/opt/huguette-post-download.sh "%L" "%F" "%N"
```

| Paramètre qBit | Signification |
|---|---|
| `%L` | Catégorie du torrent (doit être `huguette`) |
| `%F` | Chemin complet vers le fichier ou dossier téléchargé |
| `%N` | Nom du torrent |

### 5. Vérifier le fonctionnement

Après le prochain téléchargement via Huguette :

```bash
# Sur la machine qBittorrent
cat /opt/huguette_post_download.log
```

Un log réussi ressemble à :
```
2026-12-22 12:00:00 [4242] Téléchargement terminé : Mon.Livre.epub
2026-12-22 12:00:01 [4242] Mon.Livre.epub : envoyé au Book Dock BookOrbit
```

---

## Mise à jour

**Image pré-construite :**
```bash
cd ~/huguette
docker compose pull
docker compose up -d
```

**Depuis le repo (Docker) :**
```bash
cd huguette
git pull
docker compose up -d --build
```

**Depuis le repo (Python) :**
```bash
cd huguette
git pull
.venv/bin/pip install -r requirements.txt
# puis relancer uvicorn / systemctl restart huguette
```

---

## Commandes utiles

```bash
# Logs Docker
docker compose logs -f

# Redémarrer
docker compose restart

# Stopper
docker compose down

# Logs systemd
sudo journalctl -u huguette -f

# Healthcheck
curl http://localhost:8000/api/health
```

---

## Workflow de développement

> `main` est protégé — tout changement passe par une **Pull Request** dont la CI doit être verte.

### Faire une modification

```bash
# 1. Toujours partir d'un main à jour
git checkout main
git pull

# 2. Créer une branche (choisir un nom explicite)
git checkout -b feat/ma-nouvelle-fonctionnalite
# ou : fix/description-du-bug
# ou : docs/ce-que-je-documente

# 3. Coder, puis committer
git add nom-du-fichier.py          # ajouter des fichiers précis
git add frontend/app.js frontend/style.css  # ou plusieurs à la fois
git commit -m "Description courte de ce qui change"

# 4. Pousser la branche sur GitHub
git push -u origin feat/ma-nouvelle-fonctionnalite
# (la prochaine fois sur la même branche : git push suffit)

# 5. Ouvrir une Pull Request
gh pr create --title "Titre de la PR" --body "Description des changements"
# → la CI se lance automatiquement (lint, tests, image Docker + scan Trivy)
# → si tout est vert, merger sur GitHub

# 6. Après le merge, nettoyer en local
git checkout main
git pull
git branch -d feat/ma-nouvelle-fonctionnalite
```

### Corriger une erreur après un commit (avant le push)

```bash
# Modifier les fichiers, puis :
git add fichier-corrigé.py
git commit --amend --no-edit   # écrase le dernier commit
```

### Voir ce qui a changé

```bash
git status                  # fichiers modifiés / non suivis
git diff                    # changements non committés
git log --oneline -10       # 10 derniers commits
gh pr list                  # PRs ouvertes
gh run list                 # runs CI récents
```

### Déployer après merge

```bash
# Avec Docker
docker compose pull && docker compose up -d

# Dans un LXC (systemd) : relancer install.sh en root
bash /opt/huguette/install.sh

# Vérifier
curl http://localhost:8000/api/health
```

### Nommer ses branches

| Préfixe | Usage |
|---|---|
| `feat/` | Nouvelle fonctionnalité |
| `fix/` | Correction de bug |
| `docs/` | Documentation uniquement |
| `chore/` | Maintenance (deps, CI, config) |
| `refactor/` | Refactoring sans changement de comportement |

---

## Architecture

```
huguette/
├── main.py              FastAPI app + endpoints (voir la liste plus bas)
├── prowlarr.py          Client Prowlarr (recherche ebooks)
├── search.py            Recherche : éditions regroupées, fiches, présence en rayon
├── tracking.py          Suivi des demandes jusqu'à l'arrivée en rayon
├── popular.py           Bibliothèque et coups de cœur : classement, suggestions, tâche de fond
├── c411.py              Client C411 (catalogue, fichiers .torrent)
├── metadata.py          Correspondance avec Apple Books (couvertures, résumés)
├── bookorbit.py         Lecture de BookOrbit (bibliothèque et Book Dock)
├── qbittorrent.py       Client qBittorrent (ajout torrent + statut)
├── config.py            Settings via pydantic-settings (lit .env)
├── frontend/
│   ├── index.html       UI pixel art FireRed
│   ├── style.css        Thème Pokémon (avatar canvas, dialogue box, fiches)
│   ├── app.js           Recherche, coups de cœur, emprunt et suivi, tri tri-état
│   ├── *.png            Icônes du site (dessin d'Huguette)
│   └── fonts/           Polices pixel (servies localement)
├── scripts/
│   └── post-download.sh Envoi des livres terminés au Book Dock (machine qBittorrent)
├── tests/               Tests unitaires (pytest)
├── requirements.txt     Dépendances (+ requirements-dev.txt : pytest, ruff)
├── Dockerfile           Image Python 3.14-slim, user non-root, healthcheck
├── docker-compose.yml   Service `huguette` (image GHCR + build local)
├── deploy/
│   └── huguette.service Unité systemd pour install native
├── ROADMAP.md           Idées à venir
├── install.sh           Installeur LXC natif (systemd, sans Docker)
└── .github/
    ├── dependabot.yml   Mises à jour hebdomadaires proposées en PR
    └── workflows/
        ├── ci.yml       PR : lint, tests, image Docker + scan Trivy
        └── docker.yml   main : build & push multi-arch sur GHCR + scan Trivy
```

Endpoints :
- `GET  /api/health` — ping
- `GET  /api/health/deps` — état de Prowlarr et qBittorrent (503 si l'un est injoignable)
- `GET  /api/config` — réglages utiles à l'interface
- `GET  /api/search?q=…` — recherche d'ebooks via Prowlarr
- `GET  /api/search/{id}` — fiche d'un résultat que la recherche n'a pas reconnu
- `POST /api/download` — envoie à qBittorrent un résultat de recherche, désigné par son identifiant
- `GET  /api/status` — suivi des demandes
- `GET  /api/popular` — suggestions et classement des livres
- `GET  /api/covers/{id}.jpg` — couverture d'un livre
- `POST /api/popular/{hash}/download` — emprunte un livre du classement
