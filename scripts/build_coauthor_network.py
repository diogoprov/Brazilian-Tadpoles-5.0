"""
Constrói a rede de coautoria a partir do species.json e exporta JSON
no formato Cytoscape.js para a aba 'Colaborações' do site.

Pipeline:
  1. Para cada ref única do banco (DOI em minúsculas, ou texto bruto),
     separa a lista de autores e interpreta cada um (scripts/author_parser.py).
     Identidade = `Sobrenome, I` sem acentos e sem partícula inicial;
     exibição = forma acentuada mais frequente. Apelidos e homônimos
     são resolvidos à mão em scripts/author_aliases.json.
  2. Constrói grafo de coautoria (nó = autor; aresta = par de autores
     que compartilharam ≥1 paper; peso = nº de papers compartilhados).
  3. Calcula métricas (degree, betweenness, closeness, eigenvector,
     PageRank) e detecta comunidades via Louvain.
  4. Exporta `assets/data/coauthor_network.json` em formato
     Cytoscape.js: {nodes:[{data:{...}}], edges:[{data:{...}}]}.

Uso (a partir da raiz do projeto):
    python3 scripts/build_coauthor_network.py
"""
import json
import os
import sys
from collections import Counter, defaultdict
from itertools import combinations

import networkx as nx
from networkx.algorithms.community import louvain_communities

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from author_parser import parse_authors_detailed  # noqa: E402

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
JSON_IN  = os.path.join(PROJECT_ROOT, 'assets', 'data', 'species.json')
JSON_OUT = os.path.join(PROJECT_ROOT, 'assets', 'data', 'coauthor_network.json')
ALIASES  = os.path.join(PROJECT_ROOT, 'scripts', 'author_aliases.json')


def load_aliases(path=ALIASES):
    """{'aliases': {variante: canonica}, 'use_two_initials': [chave],
        'use_given_name': [chave], 'display': {canonica: nome exibido}}

    aliases           une variantes da MESMA pessoa (ex.: sobrenome composto
                      citado ora completo, ora só a última parte). A variante
                      pode ser a chave ('Costa, P') ou a chave com todas as
                      iniciais ('Melo, LSO'), quando só aquela forma é a pessoa.
    use_two_initials  separa HOMÔNIMOS: para essas chaves usa 2 iniciais
                      ('Santos, D' -> 'Santos, DL' e 'Santos, DF').
    use_given_name    separa homônimos com as MESMAS iniciais, pelo prenome
                      por extenso ('Protazio, A' -> 'Protazio, Airan' e
                      'Protazio, Arielson'). Exige nome completo no campo author.
    display           nome exibido no site, quando a forma automática perde
                      acentos (fontes em caixa alta).
    """
    if not os.path.exists(path):
        return {}, frozenset(), {}, frozenset()
    cfg = json.load(open(path, encoding='utf-8'))
    clean = lambda d: {k: v for k, v in d.items() if not k.startswith('_')}
    return (clean(cfg.get('aliases', {})), frozenset(cfg.get('use_two_initials', [])),
            clean(cfg.get('display', {})), frozenset(cfg.get('use_given_name', [])))


def ref_key(r):
    doi = (r.get('doi') or '').strip().lower()
    return ('doi:' + doi) if doi else ('raw:' + (r.get('raw') or '').strip())

def build_graph(species_data, aliases=None, two_initials=frozenset(), display_override=None,
                given_names=frozenset()):
    """Constrói grafo de coautoria a partir do species.json."""
    aliases = aliases or {}
    display_override = display_override or {}
    seen_refs = {}               # ref_key -> {'authors': [...], 'year': int}
    display = defaultdict(Counter)   # chave canônica -> formas observadas
    own_display = defaultdict(Counter)  # chave original -> formas observadas
    chars = ['ext_morph', 'internal_oral', 'chondrocranium']
    for sp in species_data['species']:
        for ch in chars:
            for r in sp[ch].get('refs', []):
                if not isinstance(r, dict): continue
                key = ref_key(r)
                if key in seen_refs: continue
                authors = []
                for k0, disp, full in parse_authors_detailed(
                        r.get('author') or '', two_initials, given_names):
                    k = aliases.get(full) or aliases.get(k0, k0)
                    display[k][disp] += 1
                    own_display[k0][disp] += 1
                    if k not in authors:
                        authors.append(k)
                if not authors: continue
                seen_refs[key] = {'authors': authors, 'year': r.get('year')}

    print(f'Refs únicas com >=1 autor parseado: {len(seen_refs)}')
    # contagem por autor
    paper_count = Counter()
    for info in seen_refs.values():
        for a in info['authors']:
            paper_count[a] += 1
    print(f'Autores únicos: {len(paper_count)}')
    print(f'Distribuição de papers/autor: 1 paper = {sum(1 for v in paper_count.values() if v==1)}, '
          f'2-5 = {sum(1 for v in paper_count.values() if 2<=v<=5)}, '
          f'6+ = {sum(1 for v in paper_count.values() if v>=6)}')

    G = nx.Graph()
    for author, n in paper_count.items():
        # nome exibido: forma mais frequente; empate -> a com mais acentos/
        # partículas (mais informativa), depois ordem alfabética
        # (formas citadas com a própria chave canônica têm prioridade)
        forms = own_display.get(author) or display[author]
        best = display_override.get(author) or \
            sorted(forms, key=lambda f: (-forms[f], -len(f.encode('utf-8')), f))[0]
        G.add_node(author, papers=n, name=best)
    # arestas: par de autores que coassinaram ao menos um paper
    edge_weight = Counter()
    edge_years = defaultdict(list)
    for info in seen_refs.values():
        a_set = sorted(set(info['authors']))
        for a, b in combinations(a_set, 2):
            edge_weight[(a, b)] += 1
            if info['year']:
                edge_years[(a, b)].append(info['year'])
    for (a, b), w in edge_weight.items():
        years = edge_years[(a, b)]
        G.add_edge(a, b, weight=w,
                   first_year=min(years) if years else None,
                   last_year=max(years) if years else None)
    print(f'Grafo: {G.number_of_nodes()} nós, {G.number_of_edges()} arestas')
    return G, seen_refs


def compute_metrics(G):
    print('Calculando métricas de centralidade...')
    deg = dict(G.degree())
    # Para grafo grande, betweenness exato é O(VE). 1300 nós ainda dá.
    btw = nx.betweenness_centrality(G, normalized=True, weight=None)
    try:
        eig = nx.eigenvector_centrality(G, max_iter=1000, tol=1e-6)
    except nx.PowerIterationFailedConvergence:
        eig = {n: 0 for n in G.nodes()}
    pr = nx.pagerank(G, alpha=0.85)
    return {'degree': deg, 'betweenness': btw, 'eigenvector': eig, 'pagerank': pr}


def detect_communities(G):
    print('Detectando comunidades (Louvain)...')
    comms = louvain_communities(G, weight='weight', seed=42)
    comm_id = {}
    for i, comm in enumerate(comms):
        for n in comm:
            comm_id[n] = i
    print(f'  {len(comms)} comunidades; maior com {max(len(c) for c in comms)} autores')
    return comm_id, len(comms)


def export_cytoscape(G, metrics, comm_id, n_comms, out_path, n_refs=None):
    nodes = []
    for n, d in G.nodes(data=True):
        nodes.append({'data': {
            'id': n,
            'name': d.get('name', n),
            'papers': d.get('papers', 1),
            'degree': metrics['degree'][n],
            'betweenness': round(metrics['betweenness'][n], 6),
            'eigenvector': round(metrics['eigenvector'][n], 6),
            'pagerank':   round(metrics['pagerank'][n],   6),
            'community': comm_id.get(n, -1),
        }})
    edges = []
    for u, v, d in G.edges(data=True):
        edges.append({'data': {
            'id': f'{u}__{v}',
            'source': u, 'target': v,
            'weight': d.get('weight', 1),
            'first_year': d.get('first_year'),
            'last_year':  d.get('last_year'),
        }})
    payload = {
        'schema_version': '1.0',
        'generated': __import__('datetime').date.today().isoformat(),
        'n_nodes': len(nodes),
        'n_edges': len(edges),
        'n_communities': n_comms,
        'n_refs': n_refs,
        'nodes': nodes,
        'edges': edges,
    }
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    print(f'\nSaved -> {out_path}  ({os.path.getsize(out_path)//1024} KB)')


def main():
    d = json.load(open(JSON_IN, encoding='utf-8'))
    aliases, two_initials, display_override, given_names = load_aliases()
    G, refs = build_graph(d, aliases, two_initials, display_override, given_names)
    metrics = compute_metrics(G)
    comm_id, n_comms = detect_communities(G)
    export_cytoscape(G, metrics, comm_id, n_comms, JSON_OUT, n_refs=len(refs))

    # Top-10 por métrica (sanity check)
    print('\n--- Top 10 por nº de papers ---')
    by_papers = sorted(G.nodes(data=True), key=lambda x: -x[1].get('papers', 0))[:10]
    for n, d in by_papers:
        print(f'  {d["papers"]:3d}  {d["name"]}')

    print('\n--- Top 10 por degree centrality (nº de coautores únicos) ---')
    top_deg = sorted(metrics['degree'].items(), key=lambda x: -x[1])[:10]
    for n, k in top_deg:
        print(f'  {k:3d}  {n}')

    print('\n--- Top 10 por betweenness (pontes entre subcomunidades) ---')
    top_btw = sorted(metrics['betweenness'].items(), key=lambda x: -x[1])[:10]
    for n, b in top_btw:
        print(f'  {b:.4f}  {n}')


if __name__ == '__main__':
    main()
