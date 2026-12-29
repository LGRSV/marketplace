r"""Marketplace das outras cidades, para o filtro de município das Oportunidades do Cronos (29/12/2026, pedido do João).
Leve: só HTTP, sem Chrome, sem login e sem IA. Cada rodada abre a primeira página de algumas buscas, as que esperam há mais tempo, e depois alguns
anúncios ainda não lidos, os mais baratos primeiro: é na página do anúncio que estão a descrição, a bateria e as fotos grandes.
As regras são as da busca de Palmas, usadas de onde já estão: acessório e troca no viagem.py, preço mínimo e chip no gerar_pagina.py, o iPhone no
regra_iphone.py, golpista no golpistas.py. Não mexe em nada de lá: grava só dados/municipios.json, .log e .trava e a pasta
dados/municipios_fotos. Tudo dentro de dados/ porque o publicar.py manda o resto desta pasta para o GitHub.

    python municipios.py            uma rodada, menos de 4 minutos
    python municipios.py --mostra   o que está guardado, por cidade

Outra cidade: uma linha em CIDADES. O número é o "buy_location" no código da página facebook.com/marketplace/gurupi-to/."""
import ast, json, msvcrt, os, random, re, shutil, sys, time, traceback, urllib.request
from collections import Counter
from datetime import datetime, timedelta
from http.client import HTTPException
from pathlib import Path
from urllib.parse import quote

import golpistas, regra_iphone, viagem
from salvar_fotos import classificar

CIDADES = {   # nome: (número no Facebook, as que fazem divisa ou ficam a cerca de uma hora de estrada). O Facebook mistura cidade de longe: só entra quem está aqui
    "Gurupi": ("108144619210745", "Aliança do Tocantins, Alvorada, Cariri do Tocantins, Crixás do Tocantins, Dueré, Figueirópolis, Formoso do Araguaia, Peixe, Sucupira"),
    "Araguaína": ("106227936075145", "Aragominas, Araguanã, Babaçulândia, Bandeirantes do Tocantins, Carmolândia, Darcinópolis, Filadélfia, Muricilândia, Nova Olinda, Palmeirante, Piraquê, Santa Fé do Araguaia, Wanderlândia"),
    "Guaraí": ("108042349216203", "Bom Jesus do Tocantins, Brasilândia do Tocantins, Colinas do Tocantins, Colméia, Fortaleza do Tabocão, Goianorte, Itapiratins, Itaporã do Tocantins, Miranorte, Pedro Afonso, Pequizeiro, Presidente Kennedy, Rio dos Bois, Santa Maria do Tocantins, Tabocão, Tupirama, Tupiratins"),
}
TERMOS = ["iphone", "smart tv", "ps5", "iphone 15", "iphone 14", "iphone 13", "iphone 16", "iphone 17", "ps4", "xbox", "nintendo switch", "televisao", "iphone 18", "galaxy s25 ultra", "galaxy s26"]
BUSCAS, LEITURAS, FOTOS_POR = 15, 5, 5   # por rodada: buscas e anúncios abertos; fotos de cada anúncio. Em 29/12, com 20 e 8 a cada 2 horas, o Facebook barrou às 15h; são 4 rodadas por dia, e cada busca volta em até um dia
PAUSA, LIMITE, SOME = (3, 4.5), 195, 72  # segundos entre um pedido e outro; segundos até não pedir mais nada; horas sem aparecer até sair
PROJ = Path(__file__).resolve().parent; DADOS = PROJ / "dados"; ARQ, FOTOS = DADOS / "municipios.json", DADOS / "municipios_fotos"
PERTO = {k: (c, n) for c, (_, v) in CIDADES.items() for n in (c, *v.split(", ")) for k in (viagem.sem_acento(n), viagem.sem_acento(n).removesuffix(" do tocantins"))}   # "Guarai" e "GUARAÍ" são a mesma Guaraí: guarda sempre o nome escrito aqui
VENDE = re.compile(r"\b(vendo|vende[- ]?se|venda)\s*(e|ou|/|,)\s*(aceito\s+)?troc[oa]s?\b|\btroc[oa]s?\s*(e|ou|/|,)\s*(vendo|vende[- ]?se|venda)\b|\b(aceito|aceita|pego)\s+trocas?\b", re.I)   # também vende: a regra de troca do viagem.py jogaria fora
PEGA = re.compile(r"\b(pego|aceit[oa]|recebo)\s+(um\s+|uma\s+|seu\s+)?\Z", re.I)   # "som automotivo, pego PS4": o PS4 não está à venda
CAMPOS = {"titulo", "preco", "preco_antes", "local", "perto", "vendedor", "descricao", "visto", "criado", "ultimo", "fotos", "lido"}; ULTIMO = [0.0]


def log(t):
    print(t)
    with open(DADOS / "municipios.log", "a", encoding="utf-8") as f: f.write(f"{datetime.now():%d/%m %H:%M:%S}  {t}\n")


# ---------------------------------------------------------------- arquivo e trava
def trava():
    """Uma rodada de cada vez. O Windows solta sozinho se o programa morrer."""
    f = open(DADOS / "municipios.trava", "a+")
    try: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); return f
    except OSError: f.close()


def pausado():
    """A pausa que o João já usa na busca de Palmas vale aqui também."""
    try: return datetime.now().date().isoformat() <= viagem.ler_json(DADOS / "pausa.json")["ate"]
    except (OSError, ValueError, KeyError, TypeError): return False


def le():
    """O que já está guardado. Arquivo estragado: começa de novo, e as próximas rodadas refazem."""
    try:
        E = json.loads(ARQ.read_text(encoding="utf-8")); E["buscas"].items(); E["anuncios"] = {i: a for i, a in E["anuncios"].items() if CAMPOS <= set(a)}; return E
    except FileNotFoundError: pass
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e: log(f"municipios.json estragado ({type(e).__name__}): começo de novo")
    return {"anuncios": {}, "buscas": {}}


def salva(E):
    """Escreve ao lado e troca de uma vez: quem está lendo nunca pega o arquivo pela metade."""
    t = ARQ.with_suffix(".tmp"); t.write_text(json.dumps(E, ensure_ascii=False, indent=1), encoding="utf-8")
    for n in range(20):
        try: return os.replace(t, ARQ)
        except PermissionError:   # o Cronos ou o OneDrive estava com ele aberto
            if n == 19: raise
            time.sleep(.25)


# ---------------------------------------------------------------- regras
def medias():
    """A média de Palmas por modelo."""
    try: E = json.loads((PROJ / "historico/medias.json").read_text(encoding="utf-8")); return {k: v[0] for k, v in E[max(E)].items() if v[0]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError): return {}


def regras():
    """Preço mínimo e máximo, acessório e chip bloqueado, como estão no gerar_pagina.py (importar rodaria a página inteira), os golpistas e as médias."""
    quer, g = {"PRECO_MIN", "PRECO_MAX", "ACESS", "CHIP"}, {"re": re}
    for n in ast.parse((PROJ / "gerar_pagina.py").read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in quer: exec(compile(ast.Module([n], []), "gerar_pagina.py", "exec"), g)
    if falta := quer - set(g): raise RuntimeError(f"o gerar_pagina.py mudou e não tem mais {', '.join(falta)}")
    G = golpistas.carregar(str(PROJ)); return {**g, "G": G, "nomes": {golpistas.nome_chave(v.get("nome")) for v in G["vendedores"].values()} - {""}, "medias": medias()}


def avalia(i, a, R):
    """Põe tipo, modelo e defeito no anúncio, com os nomes que a aba usa. Devolve por que ele fica de fora, ou vazio."""
    t, txt = VENDE.sub("vendo", a["titulo"]), a["titulo"] + "\n" + a["descricao"]; cat, mod = classificar(a["titulo"], a["descricao"]); outra, _, pos = viagem.classificar(t); a.update(cat=cat, mod=mod, c={}, alerta=viagem.cita_defeito(txt))
    if cat == "Outros" or outra != cat: return "fora das categorias"
    if PEGA.search(t[:pos]): return "é o que ele aceita na troca"
    if (m := viagem.motivo_fora({"titulo": t, "preco": a["preco"]}, cat, pos)) not in ("", "cita defeito"): return m   # com defeito aparece, marcado, como na aba
    if cat in ("TV", "Videogame") and R["ACESS"].search(t[:pos]) or cat == "Videogame" and a["preco"] < .4 * R["medias"].get(mod, 0): return "jogo ou acessório"   # abaixo de 40% da média é jogo ou peça: o mesmo corte do gerar_pagina.py
    if not R["PRECO_MIN"].get(cat, 0) <= a["preco"] <= R["PRECO_MAX"].get(cat, 10**9): return "preço simbólico ou absurdo"
    if not a["vendedor"]: return "sem o nome do vendedor"   # os do pé da página de outro anúncio vêm assim: não dá para conferir se é golpista, a busca traz depois com o nome
    if golpistas.bloqueado(R["G"], i, None, a["vendedor"]) or golpistas.nome_chave(a["vendedor"]) in R["nomes"]: return "golpista marcado"   # pelo nome: o código que o Facebook dá muda a cada visita
    if cat != "iPhone": return ""
    if R["CHIP"].search(txt): return "chip bloqueado"
    c = regra_iphone.classifica({**a, "id": i})
    if c["descarte"] in ("nao_e_aparelho", "modelo_fora_13_a_18"): return "não é iPhone 13 a 18"
    if not c["descarte"] and c["variante"] != "outro": a["mod"] = "iPhone " + c["variante"]
    a.update(c=c, alerta=a["alerta"] or c["estado"] == "com defeito"); return ""


# ---------------------------------------------------------------- Facebook
def pede(url):
    time.sleep(max(0, ULTIMO[0] + random.uniform(*PAUSA) - time.monotonic()))
    try: return viagem.baixar(url)
    finally: ULTIMO[0] = time.monotonic()


def baixa(url, arq):
    """Uma foto. Falhou: fica para a próxima."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": viagem.CABECALHOS["User-Agent"]}), timeout=15) as r: b = r.read() if r.headers.get_content_type().startswith("image/") else b""
    except (OSError, HTTPException): return False
    if b: arq.parent.mkdir(parents=True, exist_ok=True); arq.write_bytes(b)
    return bool(b)


def tudo_de(html, i):
    """O que a página diz do anúncio, junto: o Facebook reparte em vários pedaços."""
    d = {}
    def anda(o):
        if isinstance(o, dict):
            if o.get("id") == i: d.update({k: v for k, v in o.items() if v is not None})
            for v in o.values(): anda(v)
        elif isinstance(o, list):
            for v in o: anda(v)
    for m in re.finditer(r'<script type="application/json"[^>]*>(.*?)</script>', html, re.S):
        if i in m[1]:
            try: anda(json.loads(m[1]))
            except ValueError: pass
    return d


# ---------------------------------------------------------------- a rodada
def rodada():
    t0 = time.monotonic(); resta = lambda: time.monotonic() - t0 < LIMITE; E, R, agora = le(), regras(), datetime.now(); A, feitas = E["anuncios"], E["buscas"]; dia, hora = f"{agora:%Y-%m-%d}", f"{agora:%Y-%m-%d %H:%M}"; n, fotos = Counter(), {}

    def junta(L):
        """Guarda o que veio numa página: cidade da lista ou perto dela, no Tocantins, e que a aba mostraria."""
        for d in L:
            i, (perto, cidade) = d["id"], PERTO.get(viagem.sem_acento(d["cidade"]), ("", ""))
            if not perto or d["uf"] != "TO" or not i.isdigit(): continue
            if d["vendido"]: A.pop(i, None); continue
            a = A.get(i) or {"visto": dia, "preco_antes": d["preco"], "descricao": "", "condicao": "", "conta_nova": None, "fotos": 0, "lido": False}
            a.update(titulo=d["titulo"], preco=d["preco"], local=cidade, perto=perto, vendedor=d["vendedor"] or a.get("vendedor", ""), criado=f"{datetime.fromtimestamp(d['criado']):%Y-%m-%d}" if d["criado"] else a["visto"], ultimo=hora); a["fora"] = avalia(i, a, R)
            if i not in A:
                if a["fora"]: continue
                A[i] = a; n["novos"] += 1
            if d["foto"]: fotos[i] = d["foto"]

    def buscas():
        vazias = {}   # sem nenhum anúncio: pode ser falta mesmo ou o Facebook negando. Só conta como feita se uma depois dela vier com anúncio
        for c, t in sorted(((c, t) for t in TERMOS for c in CIDADES), key=lambda k: feitas.get(" | ".join(k), ""))[:BUSCAS]:
            if not resta(): break
            h = pede(f"https://www.facebook.com/marketplace/{CIDADES[c][0]}/search/?query={quote(t)}&sortBy=creation_time_descend&radius=40&exact=false")
            if '"marketplace_search"' not in h: raise viagem.Bloqueio("a página veio sem a busca")
            if not (L := viagem.extrair(h)): vazias[f"{c} | {t}"] = hora; continue
            junta(L); feitas.update(vazias, **{f"{c} | {t}": hora}); vazias.clear(); n["buscas"] += 1
        if vazias and not n["buscas"]: raise viagem.Bloqueio("nenhuma busca trouxe anúncio")

    def leituras():
        fila = sorted((i for i, a in A.items() if a["ultimo"] == hora and not a["lido"] and not a["fora"]), key=lambda i: (A[i].get("tentou", ""), A[i]["preco"] / R["medias"].get(A[i]["mod"], 1)))   # o mais barato para o modelo primeiro
        for i in fila[:LEITURAS]:
            if not resta(): break
            if i not in A: continue
            a = A[i]; a["tentou"] = hora; h = pede(f"https://www.facebook.com/marketplace/item/{i}/"); d = tudo_de(h, i); junta(viagem.extrair(h))   # a página traz outros anúncios da cidade
            if not d.get("marketplace_listing_title"): raise viagem.Bloqueio("a página do anúncio veio vazia")
            if d.get("is_sold") or d.get("is_pending") or d.get("is_hidden") or d.get("is_live") is False: A.pop(i, None); continue
            ano = (d.get("marketplace_listing_seller") or {}).get("join_time"); ano = ano and datetime.fromtimestamp(ano).year
            a.update(lido=True, descricao=((d.get("redacted_description") or {}).get("text") or "")[:3000], condicao=next((x.get("label") or "" for x in d.get("attribute_data") or [] if x.get("attribute_name") == "Condição"), ""), conta_nova=ano if ano and ano >= agora.year else None); n["lidos"] += 1
            for k, f in enumerate((d.get("listing_photos") or [])[:FOTOS_POR], 1):
                if not resta() or not baixa(f["image"]["uri"], FOTOS / i / f"{k}.jpg"): break
                a["fotos"] = max(a["fotos"], k)

    def tenta(f):
        """Bloqueio ou rede fora: para ali mesmo e só tenta de novo na próxima rodada. O que já veio fica."""
        try: f(); return ""
        except (viagem.Bloqueio, OSError, HTTPException) as e: return f"{e}" or type(e).__name__

    erro = tenta(buscas)
    for i, u in fotos.items():
        if i in A and not A[i]["fotos"] and not A[i]["fora"] and resta(): A[i]["fotos"] = int(baixa(u, FOTOS / i / "1.jpg"))
    erro = erro or tenta(leituras); velho = min(f"{agora - timedelta(hours=SOME):%Y-%m-%d %H:%M}", *(feitas.get(f"{c} | {t}", "") for c in CIDADES for t in TERMOS))   # PC desligado ou bloqueio não é sumiço: só sai depois que todas as buscas rodaram de novo sem ele
    for i in [i for i, a in A.items() if a["ultimo"] < velho]: del A[i]
    for i, a in A.items(): a["fora"] = avalia(i, a, R)   # a descrição lida agora e a regra que mudou valem para todos
    for p in FOTOS.iterdir() if FOTOS.exists() else (): p.name in A or shutil.rmtree(p, ignore_errors=True)
    E.update(cidades=list(CIDADES), quando=hora if n["buscas"] else E.get("quando", ""), erro=erro); salva(E); C = Counter(a["perto"] for a in A.values() if not a["fora"])
    log(f"{n['buscas']} buscas, {n['lidos']} anúncios abertos, {n['novos']} novos em {time.monotonic() - t0:.0f} s; no ar: " + ", ".join(f"{c} {C[c]}" for c in CIDADES) + (f"; PAROU: {erro}" if erro else "")); return 3 if erro else 0


def mostra():
    E = le(); L = [a for a in E["anuncios"].values() if not a["fora"]]; print("última busca:", E.get("quando") or "nenhuma", "|", E.get("erro") or "sem bloqueio")
    for c in CIDADES: q = [a for a in L if a["perto"] == c]; print(f"{c}: {len(q)}, {sum(a['lido'] for a in q)} já abertos;", ", ".join(f"{k} {v}" for k, v in Counter(a["local"] for a in q).most_common()), "|", ", ".join(f"{k} {v}" for k, v in Counter(a["cat"] for a in q).most_common()))
    print("de fora:", dict(Counter(a["fora"] for a in E["anuncios"].values() if a["fora"])))


def main():
    if sys.stdout: sys.stdout.reconfigure(encoding="utf-8")   # no pythonw não existe saída
    if "--mostra" in sys.argv: return mostra()
    DADOS.mkdir(exist_ok=True); t, palmas = trava(), DADOS / ".atualizando"
    if not t: return log("outra rodada ainda está rodando: fica para a próxima")
    with t:
        if pausado(): return log("a busca está em pausa")
        if palmas.exists() and time.time() - palmas.stat().st_mtime < 4 * 3600: return log("a busca de Palmas está rodando: fica para a próxima")
        try: return rodada()
        except Exception: log(traceback.format_exc()); raise


if __name__ == "__main__": sys.exit(main())
