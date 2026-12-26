#!/usr/bin/env python3
"""Sauvegarde automatique du travail de Claude Code sur docteurmajoulet.com (décision du 21/12/2026).

Les sessions cloud partent de main et leur conteneur est effacé à la fin : ce qui n'est pas poussé sur
GitHub est perdu. C'est arrivé à la planche « gris pré-épithélial » du 04/12 (restée dans l'espace
temporaire) et à la page « hémorragie prépapillaire » du 15/12 (session interrompue avant son commit).
Ce script, appelé par les hooks de .claude/settings.json, commite et pousse la branche de travail au fil
de l'eau au lieu d'attendre la fin de la tâche.

Depuis le 26/12/2026, les brouillons partent dans un dépôt PRIVÉ (remote « brouillons »), plus jamais dans le
dépôt public (décision du Dr Majoulet). « origin » ne reçoit que main (mise en ligne) et les aperçus qu'il
demande : un hook git pre-push, posé en début de session cloud, refuse tout autre push vers origin.

    debut         SessionStart          liste le travail poussé mais pas fusionné (15 derniers jours)
    outil         PostToolUse           commit local, push en arrière-plan ; au plus toutes les 2 minutes
    fin           Stop                  commit + push immédiats ; bloque la fin du tour si le push échoue
    interruption  Interrupt, SessionEnd commit + push immédiats, sans rien bloquer

Actif seulement dans les sessions cloud (CLAUDE_CODE_REMOTE=true), dont le conteneur disparaît. Sur un ordinateur, les
fichiers restent sur le disque : le script ne commite rien (le bilan de début de session est fait partout).

Garde-fous (Netlify publie main) :
- dépôt privé injoignable : la sauvegarde échoue et le dit, elle ne se rabat jamais sur le dépôt public ;
- jamais de commit sur main, ni hors d'une branche, ni pendant une fusion ou un rebase ;
- fichiers déjà suivis : toujours sauvegardés ;
- nouveaux fichiers : seulement les pages et le code (html, css, js, py, json…) et les médias rangés dans
  img/, video/ ou fonts/ ; une image JPEG ou WebP de img/ qui porte des métadonnées est refusée (TECH69AW) ;
- PDF, documents, textes bruts (txt, md, csv) et tout le reste ne partent jamais automatiquement : ils sont
  signalés à Claude et au Dr Majoulet, qui décident.

Test manuel : echo '{}' | python3 .claude/hooks/sauvegarde.py fin
"""
import fcntl
import json
import os
import struct
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BRANCHES_PROTEGEES = {'main', 'master'}
PRIVE = 'brouillons'                    # nom du remote privé
PRIVE_URL = os.environ.get('CLAUDE_BROUILLONS_URL',
                           'https://github.com/Docteurmajoulet/site-docteur-majoulet-brouillons.git')
PRE_PUSH = """#!/bin/sh
# Posé par .claude/hooks/sauvegarde.py : les brouillons ne partent pas dans le dépôt public.
# Aperçu demandé par le Dr Majoulet : APERCU_DEMANDE=1 git push origin <branche>
[ "$1" = "brouillons" ] && exit 0
[ "$2" = "@URL@" ] && exit 0
[ "$APERCU_DEMANDE" = "1" ] && exit 0
while read -r _ sha ref _; do
  case "$sha" in *[!0]*) ;; *) continue ;; esac
  case "$ref" in
    refs/heads/main) ;;
    *) echo "Refusé : $ref irait dans le dépôt PUBLIC. Brouillon : git push brouillons <branche>." >&2
       echo "Aperçu demandé par le Dr Majoulet : APERCU_DEMANDE=1 git push origin <branche>." >&2
       exit 1 ;;
  esac
done
exit 0
"""
DELAI_OUTIL = 120                       # secondes entre deux sauvegardes déclenchées par les outils
JOURS_EN_ATTENTE = 15                   # fenêtre du bilan de début de session (CLAUDE.md)
TAILLE_MAX = 25 * 1024 * 1024
TEXTE_OK = {'html', 'css', 'js', 'mjs', 'py', 'json', 'xml', 'yml', 'yaml', 'webmanifest', 'svg'}
MEDIA_OK = {'webp', 'jpg', 'jpeg', 'avif', 'png', 'gif', 'mp4', 'webm', 'woff2', 'ico'}
DOSSIERS_MEDIA = ('img', 'video', 'fonts')
EN_CLOUD = os.environ.get('CLAUDE_CODE_REMOTE') == 'true' or os.environ.get('CLAUDE_SAUVEGARDE_FORCEE') == '1'


def git(*args, timeout=60):
    try:
        return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, '', f'git {args[0]} : délai dépassé ({timeout} s)')


def dossier_git():
    d = git('rev-parse', '--git-dir').stdout.strip()
    return d if os.path.isabs(d) else os.path.join(ROOT, d)


def preparer_prive():
    """Déclare le dépôt privé, en fait la destination par défaut des push et protège le dépôt public."""
    actuel = git('remote', 'get-url', PRIVE)
    if actuel.returncode:
        git('remote', 'add', PRIVE, PRIVE_URL)
    elif actuel.stdout.strip() != PRIVE_URL:
        git('remote', 'set-url', PRIVE, PRIVE_URL)
    git('config', 'remote.pushDefault', PRIVE)
    hooks = os.path.join(dossier_git(), 'hooks')
    p, contenu = os.path.join(hooks, 'pre-push'), PRE_PUSH.replace('@URL@', PRIVE_URL)
    try:
        os.makedirs(hooks, exist_ok=True)
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                present = f.read()
            if present == contenu or 'sauvegarde.py' not in present:
                return                   # déjà posé, ou hook d'un autre outil : ne pas l'écraser
        with open(p, 'w', encoding='utf-8') as f:
            f.write(contenu)
        os.chmod(p, 0o755)
    except OSError:
        pass


def lire_etat(gd):
    try:
        with open(os.path.join(gd, 'claude-sauvegarde.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ecrire_etat(gd, etat):
    try:
        with open(os.path.join(gd, 'claude-sauvegarde.json'), 'w', encoding='utf-8') as f:
            json.dump(etat, f, ensure_ascii=False)
    except OSError:
        pass


def metadonnees(octets, jpeg):
    """Blocs EXIF, XMP, IPTC, ICC ou commentaire d'un JPEG ou d'un WebP (même lecture que check_static.py)."""
    blocs, i = [], (2 if jpeg else 12)
    while i + 4 <= len(octets):
        if jpeg:
            if octets[i] != 0xFF or octets[i + 1] == 0xDA:
                break
            m, n = octets[i + 1], struct.unpack('>H', octets[i + 2:i + 4])[0]
            if 0xE1 <= m <= 0xEF or m == 0xFE:
                blocs.append(f'0x{m:02X}')
            i += 2 + n
        else:
            if i + 8 > len(octets):
                break
            c, n = octets[i:i + 4], struct.unpack('<I', octets[i + 4:i + 8])[0]
            if c in (b'EXIF', b'XMP ', b'ICCP'):
                blocs.append(c.decode().strip())
            i += 8 + n + (n & 1)
    return blocs


def extension(rel):
    nom = os.path.basename(rel)
    return nom.rsplit('.', 1)[-1].lower() if '.' in nom else ''


def image_avec_metadonnees(rel):
    ext = extension(rel)
    if rel.split('/')[0] != 'img' or ext not in ('jpg', 'jpeg', 'webp'):
        return []
    try:
        with open(os.path.join(ROOT, rel), 'rb') as f:
            return metadonnees(f.read(), ext != 'webp')
    except OSError:
        return []


def refus_nouveau_fichier(rel):
    """Raison de ne pas sauvegarder automatiquement un nouveau fichier, ou '' s'il peut partir."""
    p = os.path.join(ROOT, rel)
    if os.path.islink(p) or not os.path.isfile(p):
        return 'pas un fichier ordinaire'
    if os.path.getsize(p) > TAILLE_MAX:
        return 'plus de 25 Mo'
    ext = extension(rel)
    if ext in TEXTE_OK:
        return ''
    if ext in MEDIA_OK:
        if rel.split('/')[0] not in DOSSIERS_MEDIA:
            return 'image ou vidéo hors de img/, video/ ou fonts/'
        blocs = image_avec_metadonnees(rel)
        return f'métadonnées dans l’image ({", ".join(blocs)})' if blocs else ''
    return 'type jamais sauvegardé automatiquement'


def operation_en_cours(gd):
    return any(os.path.exists(os.path.join(gd, n)) for n in
               ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply', 'index.lock'))


def branche_courante():
    r = git('symbolic-ref', '--short', '-q', 'HEAD')
    return r.stdout.strip() if r.returncode == 0 else ''


def commits_a_pousser(b):
    if git('rev-parse', '--verify', '-q', f'refs/remotes/{PRIVE}/{b}').returncode:
        return 1                         # branche jamais poussée
    r = git('rev-list', '--count', f'refs/remotes/{PRIVE}/{b}..HEAD')
    return int(r.stdout.strip() or 0) if r.returncode == 0 else 1


def pousser(b, fusion_permise):
    """Pousse la branche ; '' si c'est fait, sinon le message d'erreur."""
    err = ''
    for attente in (0, 2, 4, 8):
        time.sleep(attente)
        r = git('push', PRIVE, f'refs/heads/{b}:refs/heads/{b}', timeout=90)
        if r.returncode == 0:
            return ''
        err = (r.stderr or r.stdout).strip()
        rejete = any(s in err for s in ('rejected', 'non-fast-forward', 'fetch first'))
        if rejete and fusion_permise:
            # La branche distante a des commits que ce conteneur n'a pas (une autre session) : on fusionne, jamais de force.
            git('fetch', PRIVE, b, timeout=90)
            m = git('merge', '--no-edit', 'FETCH_HEAD')
            if m.returncode:
                git('merge', '--abort')
                return f'la branche distante {b} a divergé et la fusion automatique est en conflit : ' + (m.stdout or m.stderr).strip()[-300:]
        elif rejete:
            return f'la branche distante {b} a des commits absents de ce conteneur (push refusé)'
    return err[-400:]


def sauvegarder(mode):
    res = {'branche': '', 'commit': '', 'refus': [], 'erreur': '', 'sur_main': False, 'saute': ''}
    gd = dossier_git()
    if not os.path.isdir(gd):
        res['saute'] = 'pas de dépôt git'
        return res
    verrou = open(os.path.join(gd, 'claude-sauvegarde.lock'), 'w')
    try:
        fcntl.flock(verrou, fcntl.LOCK_EX | (fcntl.LOCK_NB if mode == 'outil' else 0))
    except OSError:
        res['saute'] = 'une autre sauvegarde est en cours'
        return res
    etat = lire_etat(gd)
    if mode == 'outil' and time.time() - etat.get('derniere', 0) < DELAI_OUTIL:
        res['saute'] = 'sauvegarde récente'
        return res
    b = res['branche'] = branche_courante()
    if not b:
        res['saute'] = 'HEAD détachée'
        return res
    if operation_en_cours(gd):
        res['saute'] = 'fusion, rebase ou commit en cours'
        return res
    modifie = bool(git('status', '--porcelain').stdout.strip())
    if b in BRANCHES_PROTEGEES:
        res['sur_main'] = modifie
        res['saute'] = f'branche {b} protégée'
        return res

    if modifie:
        git('add', '-u')
        nouveaux = [f for f in git('ls-files', '--others', '--exclude-standard', '-z').stdout.split('\0') if f]
        for rel in nouveaux:
            raison = refus_nouveau_fichier(rel)
            if raison:
                res['refus'].append((rel, raison))
            else:
                git('add', '--', rel)
        # Une image déjà suivie de img/ réécrite avec des métadonnées ne part pas non plus.
        for rel in [f for f in git('diff', '--cached', '--name-only', '--diff-filter=AM', '-z').stdout.split('\0') if f]:
            blocs = image_avec_metadonnees(rel)
            if blocs:
                git('reset', '-q', '--', rel)
                res['refus'].append((rel, f'métadonnées dans l’image ({", ".join(blocs)})'))
        indexes = [f for f in git('diff', '--cached', '--name-only', '-z').stdout.split('\0') if f]
        if indexes:
            liste = ', '.join(indexes[:12]) + (f' (+{len(indexes) - 12})' if len(indexes) > 12 else '')
            msg = (f'wip: sauvegarde automatique ({len(indexes)} fichier{"s" if len(indexes) > 1 else ""})\n\n'
                   f'Commit créé par .claude/hooks/sauvegarde.py (mode {mode}) pour que le travail en cours\n'
                   f'survive à la fin de la session. Fichiers : {liste}\n')
            sid = os.environ.get('CLAUDE_CODE_REMOTE_SESSION_ID', '')
            if sid:
                msg += f'\nClaude-Session: https://claude.ai/code/{sid.replace("cse_", "session_", 1)}\n'
            c = git('commit', '-q', '-m', msg)
            if c.returncode == 0:
                res['commit'] = git('rev-parse', '--short', 'HEAD').stdout.strip()
            else:
                res['erreur'] = 'commit impossible : ' + (c.stderr or c.stdout).strip()[-300:]

    etat['derniere'] = time.time()
    preparer_prive()
    if commits_a_pousser(b):
        if mode == 'outil':
            # Push détaché : le hook rend la main tout de suite ; une erreur est relevée au Stop suivant.
            journal = open(os.path.join(gd, 'claude-sauvegarde.log'), 'a')
            subprocess.Popen([sys.executable, os.path.abspath(__file__), 'pousser', b], cwd=ROOT,
                             stdin=subprocess.DEVNULL, stdout=journal, stderr=journal, start_new_session=True)
        else:
            err = pousser(b, fusion_permise=True)
            if err:
                res['erreur'] = (res['erreur'] + ' ; ' if res['erreur'] else '') + err
            etat.pop('erreur_push', None) if not err else etat.update(erreur_push=err)
    ecrire_etat(gd, etat)
    return res


def pousser_en_arriere_plan(b):
    gd = dossier_git()
    with open(os.path.join(gd, 'claude-sauvegarde-push.lock'), 'w') as v:
        fcntl.flock(v, fcntl.LOCK_EX)
        if not commits_a_pousser(b):
            return
        err = pousser(b, fusion_permise=False)   # pas de fusion : Claude travaille peut-être dans l'arbre en ce moment
        etat = lire_etat(gd)
        etat.pop('erreur_push', None) if not err else etat.update(erreur_push=err)
        ecrire_etat(gd, etat)


def refus_nouveaux(res):
    """Refus jamais encore signalés (pour ne pas répéter le même avertissement à chaque outil)."""
    gd = dossier_git()
    etat = lire_etat(gd)
    deja = set(etat.get('refus_signales', []))
    nouveaux = [(f, r) for f, r in res['refus'] if f not in deja]
    if nouveaux:
        etat['refus_signales'] = sorted(deja | {f for f, _ in nouveaux})
        ecrire_etat(gd, etat)
    return nouveaux


def texte_refus(refus):
    return ('Non sauvegardés automatiquement : '
            + ' ; '.join(f'{f} ({r})' for f, r in refus)
            + '. Si l’un d’eux doit être gardé : image finale dans img/ sans métadonnées, ou livrable hors site dans Google Drive (CLAUDE.md).')


def bilan_debut():
    git('fetch', 'origin', '--prune', '-q', timeout=40)
    prive_ok = True
    if EN_CLOUD:
        preparer_prive()
        prive_ok = git('fetch', PRIVE, '--prune', '-q', timeout=40).returncode == 0
    limite = time.time() - JOURS_EN_ATTENTE * 86400
    lignes = []
    refs = git('for-each-ref', '--sort=-committerdate', '--format=%(refname:short)\t%(committerdate:unix)\t%(subject)',
               f'refs/remotes/{PRIVE}/claude/', 'refs/remotes/origin/claude/').stdout.splitlines()
    for ligne in refs:
        ref, quand, sujet = (ligne.split('\t') + ['', ''])[:3]
        if not quand.isdigit() or int(quand) < limite:
            continue
        n = sum(1 for l in git('cherry', 'origin/main', ref).stdout.splitlines() if l.startswith('+'))
        if n:
            jour = time.strftime('%d/%m', time.localtime(int(quand)))
            lieu, nom = ref.split('/', 1)
            lignes.append(f'- {nom} ({"dépôt privé" if lieu == PRIVE else "dépôt public"}, {jour}, {n} commit{"s" if n > 1 else ""} hors de main) : {sujet}')
    entete = ('Sauvegarde automatique active (.claude/hooks/sauvegarde.py) : la branche de travail est commitée et poussée '
              'au fil de l’eau dans le dépôt PRIVÉ « brouillons » (commits « wip: sauvegarde automatique »), à chaque fin '
              'de tour et à l’interruption. Ne pousser dans origin (public) que main, sur accord, ou un aperçu qu’il demande.\n'
              if EN_CLOUD else 'Session sur un ordinateur : la sauvegarde automatique ne commite rien ici.\n')
    if not prive_ok:
        entete += ('ATTENTION : dépôt privé injoignable, rien ne sera sauvegardé hors de ce conteneur. Le dire au Dr Majoulet : '
                   'ajouter Docteurmajoulet/site-docteur-majoulet-brouillons aux dépôts de la session ou du projet. '
                   'Ne pas se rabattre sur le dépôt public.\n')
    if lignes:
        return (entete + f'Travail poussé mais pas fusionné dans main (branches claude/* des {JOURS_EN_ATTENTE} derniers jours), '
                'à signaler au Dr Majoulet avant de commencer (CLAUDE.md) :\n' + '\n'.join(lignes))
    return entete + f'Aucune branche claude/* des {JOURS_EN_ATTENTE} derniers jours n’attend de fusion dans main.'


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'outil'
    if mode == 'pousser':
        pousser_en_arriere_plan(sys.argv[2])
        return
    try:
        entree = json.load(sys.stdin) if not sys.stdin.isatty() else {}
    except ValueError:
        entree = {}

    if mode == 'debut':
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': bilan_debut()}},
                         ensure_ascii=False))
        return

    if not EN_CLOUD:
        return
    res = sauvegarder(mode)
    refus = refus_nouveaux(res)

    if mode == 'outil':
        if refus:
            print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': texte_refus(refus)}},
                             ensure_ascii=False))
        return

    if mode == 'fin':
        err = res['erreur'] or lire_etat(dossier_git()).get('erreur_push', '')
        if res['sur_main']:
            raison = ('Des fichiers sont modifiés sur main, hors de toute branche de travail : rien n’a été sauvegardé. '
                      'Crée la branche de travail (claude/…), commite et pousse avant de terminer.')
        elif err:
            raison = (f'La sauvegarde automatique n’a pas pu pousser la branche {res["branche"]} dans le dépôt privé : {err}. '
                      'Règle-le et pousse avant de terminer ; sinon, dis au Dr Majoulet que ce travail n’existe que dans ce conteneur.')
        else:
            raison = ''
        sortie = {}
        if raison and not entree.get('stop_hook_active'):
            sortie = {'decision': 'block', 'reason': raison}
        elif raison:
            sortie = {'systemMessage': 'Attention, travail non sauvegardé sur GitHub : ' + raison}
        if refus:
            sortie['systemMessage'] = (sortie.get('systemMessage', '') + ' ' + texte_refus(refus)).strip()
        if sortie:
            print(json.dumps(sortie, ensure_ascii=False))
        return
    # interruption : rien à afficher, la sauvegarde est faite.


if __name__ == '__main__':
    main()
