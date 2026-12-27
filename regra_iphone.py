"""Classifica anúncio de iPhone por regra, sem IA (27/12/2026). Mesmos campos que o Haiku devolvia."""
import re, unicodedata
sem = lambda t: "".join(c for c in unicodedata.normalize("NFKD", str(t or "")) if not unicodedata.combining(c)).lower()
MOD = re.compile(r"(?:i ?phones?|ip)\s*(?:apple\s*)?(?:de\s*)?(1[1-9]|x[rs]?|se|[5-9])(?![0-9])\s*(?:\d{2,4}\s*gb?\s*)?(e\b)?\s*(?:-|,)?\s*(pro\s*-?\s*max|promax|pro|plus|mini|air|max)?")
NOME = {"promax": "Pro Max", "pro": "Pro", "plus": "Plus", "mini": "mini", "air": "Air", "max": "Pro Max"}
PECA = re.compile(r"^(?:capa|capinha|case|pelicula|tela|display|carcaca|bateria|placa|carregador|cabo|fonte|caixa|camera|tampa|conserto|assistencia|troca de|suporte|fone)\b|\b(?:capinhas?|peliculas?|carcaca|sucata|retirada de pecas?|para pecas|so a caixa|caixa vazia|replica)\b")
SO_PECA = re.compile(r"^(?:capa|capinha|case|pelicula|tela|display|carcaca|bateria|placa|carregador|cabo|fonte|caixa|camera|tampa|conserto|assistencia|suporte|fone)")


LIXO = re.compile(r"palmas, to . a localizacao|a localizacao e aproximada|informacoes do vendedor|pesquisas relacionadas|\btags?\b[: ]")   # o que o Facebook cola depois do texto
FALSO = re.compile(r"\b(?:replica|hotwav|sabor|montado|carcaca d[oe]|so a caixa|caixa vazia|android)\b")


def modelos(t):
    r = []
    for n, e, s in MOD.findall(t):
        k = re.sub(r"[\s-]", "", s); r.append((n + ("e" if e else "") + (" " + NOME[k] if k else "")).strip())
    return list(dict.fromkeys(r))


def classifica(it):
    T, D = sem(it["titulo"]), LIXO.split(sem(it.get("descricao")))[0]; tudo = T + " \n " + D; C = sem(it.get("condicao")); P = int(it.get("preco") or 0)
    M, MD = modelos(T), modelos(D); v = M[0] if M else (MD[0] if MD else "outro"); num = lambda x: x.split()[0].rstrip("e")
    if M and len(M) == 1 and " " not in v:   # o título diz só o número e a descrição completa
        q = [x for x in MD if num(x) == num(v) and " " in x]
        if len(q) == 1 and re.search(r"^\W*(?:vendo|vende-se|troco|passo)?\s*(?:um|meu)?\s*(?:i ?phone|ip)", D): v = q[0]
    if v.endswith("Air"): v = "outro"   # como o Haiku fazia: o Air não entra na tabela
    g = re.search(r"\b(64|128|256|512)\s*(?:gb|gigas?|g\b|de memoria|de armazenamento)", tudo) or re.search(r"\b(1|2)\s*tb?\b", tudo) or re.search(r"(?:1[3-8]e?|pro|max|plus|mini|air)\s*[-,/]?\s*(128|256|512)\b", tudo) or re.search(r"\b(128|256|512)\s*(?:bb|gg|g[a-z]?b|de)\b", tudo)
    arm = "" if not g else g[1] + ("TB" if g[1] in "12" else "GB")
    b = re.search(r"(?:bateria|saude|bat\.?)[^\n%\d]{0,40}?(\d{2,3})\s*(?:%|por ?cento|\b)", tudo) or re.search(r"(\d{2,3})\s*(?:%|por ?cento)\s*(?:de|da)?\s*(?:saude|bateria|bat\b)", tudo); 
    if not (b and 50 <= int(b[1]) <= 100): b = re.search(r"\b(\d{2,3})\s*(?:de |da |a )?(?:saude|bateria)", tudo) or re.search(r"(?<!\d)([6-9]\d|100)\s?%(?!\s*(?:original|funcion|ok\b|integr|novo|perfeit|legit|operac|garant))", tudo)
    b = int(b[1]) if b and 50 <= int(b[1]) <= 100 else None
    des = ""
    if SO_PECA.search(T) or re.search(r"^\W*(?:compro|procuro)\b|a procura de", T + "\n" + D) or re.search(r"\b(?:replica|so a caixa|caixa vazia)\b", tudo): des = "nao_e_aparelho"
    elif len({num(x) for x in M}) > 1 or len({num(x) for x in MD}) > 2 and not re.search(r"\b(troc|aceito|pego|volta)", D): des = "multiplos_modelos"
    elif FALSO.search(T) or "hotwav" in D: des = "nao_e_aparelho"
    elif not M and not MD or not re.fullmatch(r"1[3-8]e?", v.split()[0]): des = "modelo_fora_13_a_18"
    elif P < 500: des = "preco_invalido"
    defe = re.search(r"\b(?:defeito|quebrad[oa]|trincad[oa]|nao (?:liga|funciona|carrega|pega)|sem face ?id|face ?id (?:nao|off|desativad|inativ|parou|com defeito)|tela (?:trincada|quebrada|com mancha)|bloquead|icloud (?:do|bloq|preso|travad)|manchas? (?:na tela|preta)|tela (?:com|tem) (?:uma )?linha|(?:com|tem) (?:apenas |so )?(?:uma )?linha na tela|quebrou|quebradinh|\btrincos?\b|parou de funcionar|traseira (?:trincada|quebrada))", re.sub(r"(?:sem|nenhum\w*|zero|nao (?:e|esta|tem|possui)|nunca|nada)\s+(?:[\w,]+\s+){0,5}(?:defeitos?|trincos?|trinc\w+|quebrad\w+|manchas?|detalhes?)|icloud (?:livre|limpo|ok)|livre de icloud", " ", tudo))
    est = "com defeito" if defe else "novo/lacrado" if re.search(r"\blacrad[oa]\b", tudo) and not re.search(r"(?:nao (?:esta|e)|ja|foi|nunca) lacrad", tudo) else "seminovo" if C.startswith("novo") or re.search(r"semi ?-?novo|zerad|impecavel|sem (?:nenhum )?(?:detalhes?|marcas?|arranho|risco)|novinho|bem conservad|otimo estado|estado de novo", C + " " + tudo) else "usado"
    ori = False if re.search(r"tela (?:trocada|paralela|incell|nao original)|(?:tela|bateria|peca)s? (?:ja )?(?:foi |foram )?trocad|desconhecid", tudo) else True if re.search(r"\b(?:tud[oa]|tod[oa]|100%|peca?s?|tela|aparelho|bateria) (?:e |sao )?origina|original|nunca (?:foi )?abert|nunca aberto|sem trocas?", tudo) else None
    return {"id": it["id"], "variante": v, "armazenamento": arm, "bateria_pct": b, "estado": est, "original": ori, "descarte": des, "observacoes": ""}