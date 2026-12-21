"""Vérifie les dates visibles sans confondre actualisation et relecture médicale."""
import datetime
import html
import re

MONTHS = dict(zip(
    'janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split(),
    range(1, 13),
))
LABEL = r'(Dernière révision|Dernière mise à jour|Informations pratiques mises à jour|Page actualisée le)'
TIME = re.compile(LABEL + r'\s*:?\s*<time\b[^>]*\bdatetime=([\"\'])([^\"\']+)\2[^>]*>(.*?)</time>', re.S)
BARE = re.compile(LABEL + r'\s*:?\s*\d{1,2}(?:<sup>er</sup>)?\s+[a-zéû]+\s+\d{4}')


def iso_day(value):
    """Jour local d'une date ISO ou d'un horodatage avec fuseau, sans changer de jour en UTC."""
    if isinstance(value, str):
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
            return datetime.date.fromisoformat(value).isoformat()
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})', value):
            return datetime.datetime.fromisoformat(value.replace('Z', '+00:00')).date().isoformat()
    raise ValueError('date ISO ou horodatage avec fuseau attendu')


def check_profile_modified(node):
    """Google attend un DateTime pour dateModified des ProfilePage (champ facultatif)."""
    types = node.get('@type', [])
    types = types if isinstance(types, list) else [types]
    if 'ProfilePage' not in types or 'dateModified' not in node:
        return []
    value = node['dateModified']
    try:
        iso_day(value)
        if 'T' not in value:
            raise ValueError('heure absente')
    except ValueError:
        return ['ProfilePage : dateModified doit être un horodatage ISO avec heure et fuseau']
    return []


def check_visible_dates(source, node):
    """Retourne les erreurs du libellé, du texte humain et du champ JSON-LD associé."""
    source = re.sub(r'<!--.*?-->|<script\b[^>]*>.*?</script>', '', source, flags=re.S)
    source = html.unescape(source)
    errors = []
    for match in BARE.finditer(source):
        errors.append(f'{match.group(1)} : date affichée sans <time datetime>')
    for match in TIME.finditer(source):
        label, _, iso, written = match.groups()
        written = re.sub(r'<[^>]*>', '', written)
        written = re.sub(r'\s+', ' ', written).strip()
        parts = re.fullmatch(r'(\d{1,2})(?:er)? ([a-zéû]+) (\d{4})', written)
        try:
            valid_iso = datetime.date.fromisoformat(iso).isoformat()
            if not parts:
                raise ValueError('texte de date non reconnu')
            day, month, year = parts.groups()
            displayed = datetime.date(int(year), MONTHS[month], int(day)).isoformat()
            if valid_iso != displayed:
                raise ValueError('dates différentes')
        except (ValueError, KeyError):
            errors.append(f'<time datetime="{iso}"> ≠ date écrite « {written} »')
        field = 'lastReviewed' if label == 'Dernière révision' else 'dateModified'
        expected = node.get(field)
        if expected:
            try:
                expected_day = iso_day(expected)
            except ValueError:
                errors.append(f'{field} {expected} : date ISO invalide (JSON-LD)')
                continue
            if iso != expected_day:
                errors.append(f'{label} affichée {iso} ≠ {field} {expected} (JSON-LD)')
    return errors
