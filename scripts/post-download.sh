#!/bin/bash
# Appelé par qBittorrent à la fin de chaque téléchargement : envoie les livres
# de la catégorie « huguette » au Book Dock de BookOrbit.
#
# Usage : post-download.sh "%L" "%F" "%N"

DOSSIER="$(dirname "$(readlink -f "$0")")"
LOG_FILE="$DOSSIER/huguette_post_download.log"

# ==========================================
# CONFIGURATION
# ==========================================
# Fichier facultatif, à protéger (chmod 600) : évite de laisser des secrets
# dans la commande enregistrée par qBittorrent.
CONFIG="${HUGUETTE_CONFIG:-$DOSSIER/huguette-post-download.env}"
# shellcheck disable=SC1090
[ -f "$CONFIG" ] && . "$CONFIG"

# URL de l'instance BookOrbit et identifiants d'un compte de service dédié
# (créé avec la seule permission "Book Dock", pas le compte web principal).
BOOKORBIT_URL="${BOOKORBIT_URL:-http://192.168.1.24:3000}"
BOOKORBIT_USER="${BOOKORBIT_USER:-huguette}"
BOOKORBIT_PASSWORD="${BOOKORBIT_PASSWORD:?BOOKORBIT_PASSWORD manquant}"

# Alerte Telegram en cas d'échec définitif (facultatif).
TELEGRAM_BOT_TOKEN="${TELEGRAM_BOT_TOKEN:-}"
TELEGRAM_CHAT_ID="${TELEGRAM_CHAT_ID:-}"

# Attente avant chaque essai, en secondes : environ 40 minutes au total, de quoi
# laisser passer un redémarrage ou une sauvegarde de BookOrbit.
ATTENTES="${ATTENTES:-0 30 120 600 1800}"

CATEGORIE="$1"
CHEMIN_SOURCE="$2"
NOM_TORRENT="$3"

# ==========================================
# FONCTIONS
# ==========================================
journal() {
    echo "$(date "+%Y-%m-%d %H:%M:%S") [$$] $*" >> "$LOG_FILE"
}

# Échappe un texte pour le placer entre guillemets (JSON, configuration curl, filename=).
echapper() {
    printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

alerter() {
    journal "ALERTE : $1"
    if [ -z "$TELEGRAM_BOT_TOKEN" ] || [ -z "$TELEGRAM_CHAT_ID" ]; then
        return
    fi
    # Le jeton passe par l'entrée standard : il n'apparaît pas dans la liste des processus.
    printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$(echapper "$TELEGRAM_BOT_TOKEN")" \
        | curl -s -m 20 -o /dev/null -f -K - \
            --data-urlencode "chat_id=$TELEGRAM_CHAT_ID" --data-urlencode "text=📚 Huguette : $1" \
        || journal "alerte Telegram non envoyée"
}

connexion() {
    printf '{"username":"%s","password":"%s"}' "$(echapper "$BOOKORBIT_USER")" "$(echapper "$BOOKORBIT_PASSWORD")" \
        | curl -s -m 30 -o /dev/null -w '%{http_code}' -c "$TEMPO/cookies" \
            -X POST "$BOOKORBIT_URL/api/v1/auth/login" \
            -H 'Content-Type: application/json' --data-binary @-
}

# Un refus net (fichier non pris en charge, mot de passe faux…) ne changera pas à l'essai suivant.
definitif() {
    case "$1" in
        408|425|429) return 1 ;;
        4??) return 0 ;;
        *) return 1 ;;
    esac
}

envoyer() {
    local fichier="$1" nom statut attente copie
    nom="$(basename "$fichier")"
    # curl coupe les chemins contenant une virgule ou un point-virgule : on passe
    # par un lien au nom neutre, et le vrai nom est transmis par filename=.
    copie="$TEMPO/livre.${nom##*.}"
    ln -sf "$(readlink -f "$fichier")" "$copie"

    for attente in $ATTENTES; do
        sleep "$attente"
        statut="$(connexion)"
        if [ "$statut" != "200" ]; then
            journal "$nom : connexion à BookOrbit impossible (HTTP $statut)"
        else
            : > "$TEMPO/reponse"
            statut="$(curl -s -m 900 -o "$TEMPO/reponse" -w '%{http_code}' -b "$TEMPO/cookies" \
                -X POST "$BOOKORBIT_URL/api/v1/book-dock/upload" \
                -F "file=@$copie;filename=\"$(echapper "$nom")\"")"
            if [ "$statut" = "201" ]; then
                journal "$nom : envoyé au Book Dock BookOrbit"
                return 0
            fi
            journal "$nom : envoi refusé (HTTP $statut) $(head -c 300 "$TEMPO/reponse")"
        fi
        definitif "$statut" && break
    done
    alerter "« $nom » est téléchargé mais n'a pas pu être envoyé à BookOrbit (HTTP $statut)."
    return 1
}

# ==========================================
# EXÉCUTION
# ==========================================
# Catégorie comparée sans tenir compte de la casse.
if [ "$(echo "$CATEGORIE" | tr '[:upper:]' '[:lower:]')" != "huguette" ]; then
    exit 0
fi
journal "Téléchargement terminé : $NOM_TORRENT"

TEMPO="$(mktemp -d)"
trap 'rm -rf "$TEMPO"' EXIT

trouves=0
while IFS= read -r -d '' fichier; do
    trouves=$((trouves + 1))
    envoyer "$fichier"
done < <(find "$CHEMIN_SOURCE" -type f -regextype posix-extended -iregex '.*\.(epub|pdf|mobi|cbz|cbr|azw3)' -print0)

if [ "$trouves" -eq 0 ]; then
    alerter "« $NOM_TORRENT » est téléchargé mais ne contient aucun livre lisible."
fi
