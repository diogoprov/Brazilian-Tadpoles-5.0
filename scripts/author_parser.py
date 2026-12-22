"""
Parser de listas de autores para a rede de coautoria.

Estratégia: primeiro SEPARAR a lista em autores individuais, depois
INTERPRETAR cada autor isoladamente. (A versão anterior aplicava três
regex sobre a string inteira e unia os matches; em listas de nomes
completos isso casava o sobrenome de um autor com a inicial do autor
seguinte: "Tiago Leite Pezzuti, Felipe Sá..." virava "Pezzuti, F".)

Formatos aceitos, inclusive misturados na mesma lista:
  Sobrenome, I. J.          "Haddad, C. F. B., Prado, C. P. A."
  SOBRENOME, I. J.          "ABREU, R. O., JUNCÁ, F. A."
  Sobrenome IJ (Vancouver)  "Giasson LOM, Haddad CFB", "Sousa PdS"
  I. J. Sobrenome           "Garcia, P. C. A., G. Vinciprova"
  Nome Completo             "Raíla Brena Araújo, Iasodhara Rodrigues Freire"
  Sobrenome, Prenome        "Klein, Benjamin, Ruth A. Regnet" (1º autor invertido)
Separadores: vírgula, ponto-e-vírgula, &, and, " e " (conjunção PT).
Removidos: "et al.", "(Ed.)", "Jr.", reticências, título colado no campo.
Reparo: vírgula faltando entre autores ("ROCHA, C. F. POMBAL, J. P.").

Cada autor vira um par (chave, exibição):
  chave     identidade para casar variantes: sem acentos, sem partículas
            iniciais (de, da, do...), partes unidas por hífen, + 1ª inicial.
            "do Nascimento, F. A. C." e "Nascimento, F." -> "Nascimento, F"
  exibição  forma legível, com acentos: "do Nascimento, F"
Casos que o parser não tem como decidir sozinho (sobrenome composto citado
ora inteiro, ora só a última parte; homônimos) ficam em author_aliases.json.
"""
import re
import unicodedata

PARTICLES = {'de', 'da', 'do', 'dos', 'das', 'd', 'del', 'della', 'delle',
             'di', 'du', 'van', 'von', 'der', 'den', 'la', 'le', 'e', 'y'}

# Sufixos geracionais removidos (só quando precedidos de espaço).
# Filho/Neto/Júnior NÃO entram: no Brasil fazem parte do sobrenome
# ("Silva-Filho") e "Neto" também ocorre como sobrenome inteiro.
_SUFFIX_RE = re.compile(r'(?<=\s)(?:Jr|Sr|II|III|IV)\.?(?=[\s,;]|$)')
# 'JR' maiúsculo só é sufixo depois de sobrenome em caixa alta
# ("BALDISSERA JR"); em "Ernetti JR" são as iniciais J. R.
_SUFFIX_CAPS_RE = re.compile(r'(?<=[A-ZÀ-Ý]{3})\s+(?:JR|SR)\.?(?=[\s,;]|$)')
# Título colado no campo de autor: ". Descrição da morfologia do ..."
_TITLE_TAIL_RE = re.compile(r'\.\s+[A-ZÀ-Ý][a-zà-ÿ]+(?:\s+[a-zà-ÿ]+){2,}.*$')
# Partículas que aparecem embutidas em iniciais Vancouver ('PdS', 'PCdeA')
_INI_PART = {'d', 'de', 'da', 'do', 'dos', 'das'}


def strip_accents(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s)
                   if not unicodedata.combining(c))


def _is_particle(t):
    return t.lower() in PARTICLES


def _ptok(t):
    """Partícula dentro de um nome: 'de', 'De', 'DE', 'd.'. Letras
    maiúsculas soltas ('E', 'D', 'Y') não contam: são iniciais."""
    t = t.rstrip('.')
    return _is_particle(t) and (t.islower() or len(t) >= 2)


def _camel_ini(t):
    """Iniciais Vancouver coladas e irregulares: 'VcdASo' (>=2 maiúsculas)."""
    c = _clean(t)
    return (c.isalpha() and 2 <= len(c) <= 8 and c[0].isupper()
            and sum(ch.isupper() for ch in c) >= 2 and c[1:].lower() != c[1:]
            and not re.match(r'(Mc|Mac)[A-Z]', c))


# ---------------------------------------------------------------- normalização
def normalize_author_string(s):
    s = unicodedata.normalize('NFC', s or '')
    s = re.sub(r"[’‘`´]", "'", s)
    s = re.sub(r'[‐-―−]', '-', s)          # travessões -> hífen
    s = re.sub(r'\((?:eds?|orgs?|coords?|comps?)\.?\)', ' ', s, flags=re.I)
    s = re.sub(r'\bet\.?\s*al\.?', ' ', s, flags=re.I)
    s = s.replace('…', ' ').replace('...', ' ')
    s = re.sub(r'\s*-\s*', '-', s)                         # "Carvalho -E- Silva"
    s = re.sub(r'\s*(?:&|\band\b)\s*', ', ', s, flags=re.I)
    s = re.sub(r'(?<=[a-zà-ÿ.])\s+e\s+(?=[A-ZÀ-Ý])', ', ', s)  # conjunção PT
    s = s.replace(';', ',')
    s = re.sub(r'\.(?=[A-Za-zÀ-ÿ])', '. ', s)              # "D. J.Rodrigues"
    s = _TITLE_TAIL_RE.sub('', s)
    s = _SUFFIX_RE.sub(' ', s)
    s = _SUFFIX_CAPS_RE.sub(' ', s)
    s = re.sub(r'\s+', ' ', s)
    s = re.sub(r'\s+,', ',', s)
    s = re.sub(r',(?:\s*,)+', ',', s)
    return s.strip(' ,.')


# ---------------------------------------------------------------- tokens
def _clean(t):
    return re.sub(r"[.\-]", "", t)


def _ini_like(t, max_len=4):
    """Token com cara de iniciais: 'F.', 'FM', 'R.D.'; e, no estilo
    Vancouver, com partícula embutida: 'PdS', 'FdM', 'PCdeA', 'LMFde'."""
    c = _clean(t)
    if not c or not c.isalpha():
        return False
    if c.isupper():
        return len(c) <= max_len
    # remove partículas minúsculas embutidas; o resto tem de ser maiúsculas
    c2 = re.sub(r'[a-z]+', lambda m: '' if m.group(0) in _INI_PART else '#', c)
    return '#' not in c2 and len(c2) >= 1 and c[0].isupper() and len(c2) <= max_len \
        and c[:2] not in ('De', 'Da', 'Do')


def _is_name_word(t):
    """Palavra de nome. Maiúsculas com até 3 letras são tratadas como iniciais
    (exceto partículas: 'DA SILVA', 'DE ALMEIDA')."""
    if _ptok(t):
        return True
    c = re.sub(r"^[A-Za-z]'", '', t).replace('-', '').replace("'", '')
    if not c or not c.isalpha():
        return False
    if c.isupper() and len(c) <= 3:
        return False
    return c[0].isupper()


def is_initials_piece(p):
    """Peça só de iniciais: 'R. O.', 'C.F.B.', 'JP', 'D. de C.', 'F.a.C.'."""
    toks = [t for t in re.split(r'[\s.]+', p) if t]
    if not toks:
        return False
    cap = False
    for t in toks:
        if t.islower() and _is_particle(t):
            continue
        if len(t) == 1 and t.isalpha():
            cap = True
            continue
        if _ini_like(t, max_len=3):
            cap = True
            continue
        return False
    return cap


def is_surname_only_piece(p):
    toks = p.split()
    if not toks or any('.' in t for t in toks):
        return False
    if all(_is_name_word(t) for t in toks) and any(not _ptok(t) for t in toks):
        return True
    # 'DE SÁ', 'Del': caixa alta curta é aceita se houver partícula
    return any(_ptok(t) for t in toks) and all(
        t.replace('-', '').isalpha() and (t[0].isupper() or _ptok(t)) for t in toks)


def is_given_names_piece(p):
    """Prenomes por extenso: 'Miquéias', 'Pedro H. S', 'Caio Vinicius De'."""
    toks = p.split()
    if not toks:
        return False
    first = toks[0]
    if _ptok(first) or _ini_like(first) or not _is_name_word(first):
        return False
    return all(_is_name_word(t) or _ini_like(t)
               or (len(t.strip('.')) == 1 and t[0].isalpha()) for t in toks)


def _letters(tok, vancouver=False):
    """Letras de inicial de um token ('R.D.' -> 'RD', 'PdS' -> 'PS',
    'Tiago' -> 'T', 'CÉLIO' -> 'C'). vancouver=True aceita blocos longos
    de iniciais depois do sobrenome ('MIRRD')."""
    if _ini_like(tok, max_len=8 if vancouver else 4) or (vancouver and _camel_ini(tok)):
        return ''.join(ch for ch in strip_accents(_clean(tok)) if ch.isupper())
    return strip_accents(tok)[:1].upper()


def initial_letters(ini):
    """Letras das iniciais/prenomes de uma peça, ignorando partículas."""
    out = ''
    for t in re.split(r'[\s.\-]+', ini or ''):
        if not t or _ptok(t) or (t.islower() and _is_particle(t)):
            continue
        out += _letters(t)
    return out


def first_given_name(p):
    """Primeiro prenome por extenso ('Airan dos Santos' -> 'Airan'), ou ''
    quando a peça começa por inicial ('A. dos Santos')."""
    toks = (p or '').split()
    if not toks or '.' in toks[0] or _ptok(toks[0]) or _ini_like(toks[0]) \
            or not _is_name_word(toks[0]) or len(toks[0]) < 3:
        return ''
    return _cap(toks[0])


# ---------------------------------------------------------------- um autor
def _split_leading_initials(toks):
    """Consome iniciais no início ('F.', 'F.M.', 'de' entre iniciais)."""
    i, ini = 0, []
    while i < len(toks):
        t = toks[i]
        if _ini_like(t) and ('.' in t or len(_clean(t)) == 1):
            ini.append(t); i += 1; continue
        if (t.islower() and _ptok(t) and ini and i + 1 < len(toks)
                and _ini_like(toks[i + 1]) and '.' in toks[i + 1]):
            i += 1; continue
        break
    return ini, toks[i:]


def _surname_tail(toks):
    """Índice onde começa o sobrenome num nome completo: última palavra
    mais as partículas imediatamente antes ('... do Nascimento')."""
    k = len(toks) - 1
    while k > 0 and _ptok(toks[k - 1]):
        k -= 1
    return k


def _rest_is_surname(rest):
    """Sobrenome após iniciais. A última palavra pode ser caixa alta curta
    ('R. O. DE SA', 'P. J. R. KOK')."""
    if not rest:
        return False
    *head, last = rest
    ok_last = _is_name_word(last) or (last.isalpha() and last.isupper() and len(last) >= 2)
    return ok_last and all(_is_name_word(t) for t in head)


def parse_piece(p, full_name_list=False):
    """Interpreta UM autor. Devolve (sobrenome, letras_iniciais, prenome) ou
    None; prenome é '' quando a fonte só traz iniciais.

    full_name_list: a lista usa nomes completos ("Lucas M. Botelho, ...");
    então em "L. Felipe Toledo" o sobrenome é só a última palavra.
    """
    toks = p.split()
    if not toks:
        return None
    if len(toks) == 1:
        return (toks[0], '', '') if _is_name_word(toks[0]) else None
    caps = all(t.isupper() for t in toks
               if re.sub(r"[.\-']", '', t).isalpha())
    if full_name_list and caps and '.' not in p:
        # "MARIANA VAINI": nome completo em caixa alta, sem iniciais
        k = _surname_tail(toks)
        return (' '.join(toks[k:]), ''.join(_letters(t) for t in toks[:k] if not _ptok(t)),
                first_given_name(' '.join(toks[:k])))

    # A) iniciais antes do sobrenome: "F. M. Silva", "F. de M. Magalhães"
    ini, rest = _split_leading_initials(toks)
    if ini and _rest_is_surname(rest):
        letters = ''.join(_letters(t) for t in ini)
        if full_name_list and len(rest) > 1:
            k = _surname_tail(rest)
            letters += ''.join(_letters(t) for t in rest[:k] if not _ptok(t))
            rest = rest[k:]
        return ' '.join(rest), letters, ''

    # B) iniciais depois do sobrenome: "Heyer WR", "Peixoto M. A. A.",
    #    "Sousa PdS", "Moroti M. de T" (mantém ao menos 1 palavra de sobrenome)
    # em peça toda em caixa alta, palavras de 5+ letras são sobrenomes
    # ("CÉLIO F. B. HADDAD"); em caixa mista aceita 'MIRRD', 'VcdASo'
    j, max_ini = len(toks), (4 if caps else 6)
    while j > 1:
        t = toks[j - 1]
        if _ini_like(t, max_len=max_ini) or (not caps and _camel_ini(t)):
            j -= 1
        elif t.islower() and _ptok(t) and j < len(toks) and j - 2 >= 1 \
                and _ini_like(toks[j - 2]):
            j -= 1
        else:
            break
    if j < len(toks) and all(_is_name_word(t) for t in toks[:j]):
        letters = ''.join(_letters(t, vancouver=True) for t in toks[j:]
                          if not (t.islower() and _ptok(t)))
        return ' '.join(toks[:j]), letters, ''

    # C) nome completo: "Denise de C. Rossa-Feres", "Filipe A. C. Do Nascimento"
    if all(_is_name_word(t) or _ini_like(t) for t in toks) \
            and _is_name_word(toks[-1]) and not _ptok(toks[-1]):
        k = _surname_tail(toks)
        given = [t for t in toks[:k] if not _ptok(t)]
        return (' '.join(toks[k:]), ''.join(_letters(t) for t in given),
                first_given_name(' '.join(toks[:k])))
    return None


def _split_initials_then_name(x):
    """'C. F. POMBAL' -> ('CF', 'POMBAL'): vírgula faltando entre autores."""
    ini, rest = _split_leading_initials(x.split())
    if ini and _rest_is_surname(rest):
        return ''.join(_letters(t) for t in ini), ' '.join(rest)
    return None


def _looks_full_name(p, nxt):
    """Peça no formato 'Prenome ... Sobrenome' (e não 'Sobrenome Composto'
    seguido das iniciais na peça seguinte)."""
    toks = p.split()
    if len(toks) < 2 or (nxt is not None and is_initials_piece(nxt)):
        return False
    return is_given_names_piece(toks[0]) and _is_name_word(toks[-1]) \
        and not _ini_like(toks[0]) and not _ini_like(toks[-1])


def split_authors(s):
    """Lista normalizada -> [(sobrenome, letras_iniciais, prenome), ...]."""
    pieces = [p.strip(' .') for p in s.split(',')]
    pieces = [p for p in pieces if p]
    full_names = any(_looks_full_name(p, pieces[i + 1] if i + 1 < len(pieces) else None)
                     for i, p in enumerate(pieces))
    out, i = [], 0
    while i < len(pieces):
        p = pieces[i]
        nxt = pieces[i + 1] if i + 1 < len(pieces) else None
        if nxt is not None and is_surname_only_piece(p):
            if is_initials_piece(nxt):
                out.append((p, initial_letters(nxt), '')); i += 2; continue
            # reparo de vírgula faltando: "ROCHA, C. F. POMBAL, J. P." —
            # só se a peça depois confirmar o padrão (iniciais, ou outra
            # "iniciais + sobrenome"), ou se for o fim da lista
            after = pieces[i + 2] if i + 2 < len(pieces) else None
            rep = _split_initials_then_name(nxt)
            if rep and (after is None or is_initials_piece(after)
                        or _split_initials_then_name(after)):
                out.append((p, rep[0], ''))
                pieces[i + 1] = rep[1]
                i += 1; continue
            # 1º autor invertido com prenome por extenso:
            # "Ferrão, Miquéias", "Klein, Benjamin, Ruth A. Regnet"
            if i == 0 and sum(not _ptok(t) for t in p.split()) == 1 \
                    and is_given_names_piece(nxt):
                out.append((p, initial_letters(nxt), first_given_name(nxt))); i += 2; continue
        r = parse_piece(p, full_name_list=full_names)
        if r:
            out.append(r)
        i += 1
    return out


# ---------------------------------------------------------------- forma canônica
def _cap(w):
    if _is_particle(w):
        return w.lower()
    if "'" in w:                     # d'Heursel, D'HEURSEL -> d'Heursel
        a, _, b = w.partition("'")
        return (a.lower() if len(a) == 1 else _cap(a)) + "'" + _cap(b)
    if w.isupper():                  # "PROVETE" -> "Provete"; "McDiarmid" fica
        return w[:1] + w[1:].lower()
    return w[:1].upper() + w[1:]


def display_surname(sur):
    words = sur.split()
    if len(words) == 1 and _is_particle(words[0]):
        return words[0][:1].upper() + words[0][1:].lower()
    return ' '.join('-'.join(_cap(x) for x in w.split('-')) for w in words)


def surname_key(sur):
    s = re.sub(r"\b[A-Za-z]'", '', strip_accents(sur))     # d'Heursel -> Heursel
    words = [w for w in re.split(r"[\s\-']+", s) if w]
    while len(words) > 1 and _is_particle(words[0]):
        words.pop(0)
    return '-'.join(w.lower() if _is_particle(w) and len(words) > 1
                    else w[:1].upper() + w[1:].lower() for w in words)


def make_author(surname, letters, two_initials_keys=frozenset(),
                given='', given_name_keys=frozenset()):
    """(sobrenome, iniciais[, prenome]) -> (chave, exibição)."""
    surname = surname.replace('.', ' ').strip()
    skey = surname_key(surname)
    disp = display_surname(surname)
    if not letters:
        return skey, disp
    base = f'{skey}, {letters[0]}'
    if base in given_name_keys and given:
        return f'{skey}, {strip_accents(given)}', f'{disp}, {given}'
    if base in two_initials_keys and len(letters) >= 2:
        return f'{skey}, {letters[:2]}', f'{disp}, {letters[:2]}'
    return base, f'{disp}, {letters[0]}'


def parse_authors_detailed(author_str, two_initials_keys=frozenset(),
                           given_name_keys=frozenset()):
    """Como parse_authors, mas devolve também a chave com TODAS as iniciais
    ('Melo, LSO'), usada em author_aliases.json quando só uma forma de
    citação deve ser unida a outra pessoa (homônimos de 1 inicial).

    given_name_keys: chaves em que nem as iniciais completas separam as
    pessoas ('Protazio, A': Airan e Arielson dos Santos Protázio são ambos
    A. S.); nelas usa o prenome, se a fonte o traz por extenso."""
    s = normalize_author_string(author_str)
    if not s:
        return []
    out, seen = [], set()
    for sur, letters, given in split_authors(s):
        key, disp = make_author(sur, letters, two_initials_keys, given, given_name_keys)
        if key and key not in seen:
            seen.add(key)
            by_name = given and key.endswith(f', {strip_accents(given)}')
            full = key if by_name else f'{surname_key(sur.replace(".", " ").strip())}, {letters}' if letters else key
            out.append((key, disp, full))
    return out


def parse_authors(author_str, two_initials_keys=frozenset(), given_name_keys=frozenset()):
    """String de autores -> [(chave, exibição), ...], sem repetir chave."""
    return [(k, d) for k, d, _ in
            parse_authors_detailed(author_str, two_initials_keys, given_name_keys)]
