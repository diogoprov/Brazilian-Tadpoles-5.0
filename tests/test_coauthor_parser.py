"""
Testes de regressão do parser de autores (scripts/author_parser.py).

Rodar a partir da raiz do projeto:
    python3 -m unittest discover -s tests -v

Cada caso abaixo é uma string REAL do species.json (ou um formato que já
apareceu lá) e a lista esperada de chaves de autor. Ao corrigir um caso
novo, acrescente-o aqui antes de mexer no parser.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
from author_parser import parse_authors, parse_authors_detailed, surname_key  # noqa: E402


def keys(s, **kw):
    return [k for k, _ in parse_authors(s, **kw)]


def names(s):
    return [d for _, d in parse_authors(s)]


CASES = [
    # --- nomes completos (formato dos formulários de contribuição) -----------
    ('Raíla Brena Araújo, Iasodhara Rodrigues Freire, '
     'Filipe Augusto Cavalcanti do Nascimento, Tiago Leite Pezzuti',
     ['Araujo, R', 'Freire, I', 'Nascimento, F', 'Pezzuti, T']),
    ('Tiago Leite Pezzuti, Felipe Sá Fortes Leite, Denise de C. Rossa-Feres, '
     'Paulo Christiano Anchietta Garcia',
     ['Pezzuti, T', 'Leite, F', 'Rossa-Feres, D', 'Garcia, P']),
    ('Pedro Marinho, Carlos Eduardo Costa-Campos, Tiago L. Pezzuti, '
     'Rafael F. Magalhães, Marcos R.D. Souza, Célio F.B. Haddad, '
     'Ariovaldo A. Giaretta & Thiago R. De Carvalho',
     ['Marinho, P', 'Costa-Campos, C', 'Pezzuti, T', 'Magalhaes, R',
      'Souza, M', 'Haddad, C', 'Giaretta, A', 'Carvalho, T']),
    ('Lucas M. Botelho, Ana Clara F. Barbosa, Joelma S. Prado, Mariana Pedrozo, '
     'Matheus de Toledo Moroti, L. Felipe Toledo & Edelcio Muscat',
     ['Botelho, L', 'Barbosa, A', 'Prado, J', 'Pedrozo, M', 'Moroti, M',
      'Toledo, L', 'Muscat, E']),
    ('MARIANA VAINI, PEDRO MARINHO, KATYUSCIA ARAUJO-VIEIRA, CÉLIO F. B. HADDAD',
     ['Vaini, M', 'Marinho, P', 'Araujo-Vieira, K', 'Haddad, C']),
    ('Etielle B. Andrade, Johnny S. Ferreira, André M.G. Takazone, '
     'Anna Evelin C. Libório, Luiz N. Weber',
     ['Andrade, E', 'Ferreira, J', 'Takazone, A', 'Liborio, A', 'Weber, L']),

    # --- Sobrenome, Iniciais --------------------------------------------------
    ('Haddad, C. F. B., Prado, C. P. A.', ['Haddad, C', 'Prado, C']),
    ('ABREU, R. O., JUNCÁ, F. A.', ['Abreu, R', 'Junca, F']),
    ('Rossa-Feres, D. de C.; Nomura, F.', ['Rossa-Feres, D', 'Nomura, F']),
    ('DA SILVA, M. I., SCHIESARI, L. C., MENIN, M',
     ['Silva, M', 'Schiesari, L', 'Menin, M']),
    ('MALAGOLI, L. R., DE SÁ, F. P., CANEDO, C., HADDAD, C. F. B',
     ['Malagoli, L', 'Sa, F', 'Canedo, C', 'Haddad, C']),
    ('Do Nascimento, F.a.C., De Sa, R.O., Garcia, P.C.A',
     ['Nascimento, F', 'Sa, R', 'Garcia, P']),
    ('Dias, P. H. d. S., A. M. P. T. d. Carvalho-e-Silva, and S. P. d. Carvalho-e-Silva',
     ['Dias, P', 'Carvalho-e-Silva, A', 'Carvalho-e-Silva, S']),
    ('Carvalho-E-Silva, S. P. D. and Carvalho -E- Silva , A. M. P. T',
     ['Carvalho-e-Silva, S', 'Carvalho-e-Silva, A']),
    ('FATORELLI, P., COSTA, P. N., LAIA, R. C., ALMEIDA-SANTOS,M. ,VAN SLUYS, M. '
     '& ROCHA, C. F. D',
     ['Fatorelli, P', 'Costa, P', 'Laia, R', 'Almeida-Santos, M', 'Sluys, M',
      'Rocha, C']),
    ('Neto, A. M.', ['Neto, A']),                         # Neto como sobrenome
    ('Breder Jr., C. M', ['Breder, C']),                  # sufixo removido
    ("d'Heursel, A.T", ['Heursel, A']),
    ("D'HEURSEL, A.&F. A.BALDISSERA JR", ['Heursel, A', 'Baldissera, F']),
    ('May, R. V., Medina–Müller, M., Donnelly, M. A. & Summers, K',
     ['May, R', 'Medina-Muller, M', 'Donnelly, M', 'Summers, K']),
    ('Lima, A. P., ..., Magnusson, W. E.', ['Lima, A', 'Magnusson, W']),

    # --- vírgula faltando entre autores ---------------------------------------
    ('ANDRADE, S. P., SANTOS, D. L., ROCHA, C. F. POMBAL, J. P. , VAZ-SILVA, W',
     ['Andrade, S', 'Santos, D', 'Rocha, C', 'Pombal, J', 'Vaz-Silva, W']),
    ('Provete, D.B. Garey, M.V. Toledo, L. F. Nascimento, J. Nascimento, L.B., '
     'Rossa-Feres, D.C. Haddad, C.F.B',
     ['Provete, D', 'Garey, M', 'Toledo, L', 'Nascimento, J', 'Nascimento, L',
      'Rossa-Feres, D', 'Haddad, C']),
    ('Lourenço-de-Morais, R. Campos, F.S. Toledo, F',
     ['Lourenco-de-Morais, R', 'Campos, F', 'Toledo, F']),

    # --- iniciais antes do sobrenome / formato misto -------------------------
    ('Garcia, P. C. A., G. Vinciprova', ['Garcia, P', 'Vinciprova, G']),
    ('Pezzuti, T. L., F. S. F. Leite, D. de C. Rossa-Feres, and P. C. de A. Garcia',
     ['Pezzuti, T', 'Leite, F', 'Rossa-Feres, D', 'Garcia, P']),
    ('Peixoto, O. L. and M. d. R. Gomes', ['Peixoto, O', 'Gomes, M']),
    ('Nascimento, F. A. C., T. Mott, J. A. Langone, C. A. Davis, and R. O. De Sá',
     ['Nascimento, F', 'Mott, T', 'Langone, J', 'Davis, C', 'Sa, R']),
    ('FOUQUET, A., Q. MARTINEZ, P. GAUCHER, AND P. J. R. KOK',
     ['Fouquet, A', 'Martinez, Q', 'Gaucher, P', 'Kok, P']),

    # --- Vancouver ------------------------------------------------------------
    ('Giasson LOM, Haddad CFB', ['Giasson, L', 'Haddad, C']),
    ('RUAS DS, MENDES CVDM, SZPEITER BB, and SOLÉ M',
     ['Ruas, D', 'Mendes, C', 'Szpeiter, B', 'Sole, M']),
    ('Sousa PdS, Azevedo CAS, Barros MC, Fraga EC, Guedes TB',
     ['Sousa, P', 'Azevedo, C', 'Barros, M', 'Fraga, E', 'Guedes, T']),
    ('Rocha PC, Sena LMFde, Pezzuti TL, Leite FSF, Garcia PCdeA',
     ['Rocha, P', 'Sena, L', 'Pezzuti, T', 'Leite, F', 'Garcia, P']),
    ('Oliveira MIRRD, Weber LN, Napoli MF', ['Oliveira, M', 'Weber, L', 'Napoli, M']),
    ('Pedrozo M, Botelho LM, Moroti M. de T, Toledo LF',
     ['Pedrozo, M', 'Botelho, L', 'Moroti, M', 'Toledo, L']),
    ('Carrasco-Medina AS, Ernetti JR, Botelho LM',   # JR = iniciais, não "Júnior"
     ['Carrasco-Medina, A', 'Ernetti, J', 'Botelho, L']),
    ('De Andrade EB, Pombal Jr JP', ['Andrade, E', 'Pombal, J']),
    ('Mira-Mendes CVD, Dias JF, Neto EMDS, Zina J',
     ['Mira-Mendes, C', 'Dias, J', 'Neto, E', 'Zina, J']),
    ('Duellman WE, JJ Wiens', ['Duellman, W', 'Wiens, J']),

    # --- 1º autor invertido com prenome por extenso ---------------------------
    ('Ferrão, Miquéias, et al', ['Ferrao, M']),
    ('Santos, Danusy Lopes, et al', ['Santos, D']),
    ('Mira-Mendes, Caio Vinicius De, et al', ['Mira-Mendes, C']),
    ('Klein, Benjamin, Ruth A. Regnet, Markus Krings & Dennis Rödder',
     ['Klein, B', 'Regnet, R', 'Krings, M', 'Rodder, D']),

    # --- lixo no campo de autor ----------------------------------------------
    ('NASCIMENTO, Clara Grangeiro Rodrigues. Descrição da morfologia do aparato '
     'hiobranquial e da musculatura condrocraniana larval em espécies de Hylodidae',
     ['Nascimento, C']),
    ('dos Santos Dias, P. H. The remarkable larval anatomy of Proceratophrys '
     'minuta Napoli, Cruz, Abreu and Del-Grande',
     ['Santos-Dias, P']),
    ('Pirani, et al', ['Pirani']),
    ('', []),
]


class TestParseAuthors(unittest.TestCase):
    def test_cases(self):
        for s, expected in CASES:
            with self.subTest(s=s[:70]):
                self.assertEqual(keys(s), expected)

    def test_display_keeps_accents_and_particles(self):
        self.assertEqual(
            names('Filipe Augusto Cavalcanti do Nascimento, Raíla Brena Araújo'),
            ['do Nascimento, F', 'Araújo, R'])
        self.assertEqual(names('CARVALHO-E-SILVA, S. P.'), ['Carvalho-e-Silva, S'])

    def test_no_duplicate_author_in_one_ref(self):
        s = ('J. D. LIMA, S. M. SOUZA, M. T. RODRIGUES, '
             'J. D. LIMA, S. M. SOUZA, M. T. RODRIGUES')
        self.assertEqual(keys(s), ['Lima, J', 'Souza, S', 'Rodrigues, M'])

    def test_two_initials_for_homonyms(self):
        two = frozenset({'Santos, D'})
        self.assertEqual(keys('Santos, D. L., Andrade, S. P.', two_initials_keys=two),
                         ['Santos, DL', 'Andrade, S'])
        self.assertEqual(keys('Santos, D. F.', two_initials_keys=two), ['Santos, DF'])

    def test_given_name_for_same_initials(self):
        # Airan e Arielson dos Santos Protázio: ambos 'Protázio, A. S.'
        given = frozenset({'Protazio, A'})
        s = ('Airan dos Santos Protázio, Vívian Gama, Daniel Oliveira Mesquita, '
             'Luiz Norberto Weber, Marcelo Felgueiras Napoli, Arielson dos Santos Protázio')
        self.assertEqual(keys(s, given_name_keys=given),
                         ['Protazio, Airan', 'Gama, V', 'Mesquita, D', 'Weber, L',
                          'Napoli, M', 'Protazio, Arielson'])
        # só iniciais: não há como decidir, fica na chave comum
        self.assertEqual(keys('PROTAZIO, A. S.', given_name_keys=given), ['Protazio, A'])
        self.assertEqual(keys('Protázio, Arielson dos Santos, et al', given_name_keys=given),
                         ['Protazio, Arielson'])

    def test_surname_key(self):
        self.assertEqual(surname_key('do Nascimento'), 'Nascimento')
        self.assertEqual(surname_key('Carvalho -E- Silva'.replace(' ', '')),
                         'Carvalho-e-Silva')
        self.assertEqual(surname_key('Vera Candioti'), 'Vera-Candioti')
        self.assertEqual(surname_key("d'Heursel"), 'Heursel')


try:
    import networkx  # noqa: F401
    HAS_NX = True
except ImportError:
    HAS_NX = False


@unittest.skipUnless(HAS_NX, 'networkx não instalado (pip install networkx)')
class TestAliases(unittest.TestCase):
    """Apelidos por chave e por iniciais completas (author_aliases.json)."""

    def test_full_initials_key(self):
        full = [f for _, _, f in parse_authors_detailed('PROVETE, D.B.; Melo, L. S. O.; Garey, M. V.')]
        self.assertEqual(full, ['Provete, DB', 'Melo, LSO', 'Garey, MV'])
        # Lizane da Silva Melo (Menin et al.) NÃO é Lilian S. Ouchi-Melo
        full = [f for _, _, f in parse_authors_detailed('Menin, M., L. d. S. Melo, and A. P. Lima')]
        self.assertEqual(full[1], 'Melo, LS')

    def test_build_graph_applies_aliases(self):
        import build_coauthor_network as b

        def ref(author, doi):
            return {'author': author, 'doi': doi, 'year': 2020}
        data = {'species': [{
            'ext_morph': {'refs': [
                ref('Provete, D. B., Melo, L. S. O.', '10.1/a'),
                ref('Garey, M. V., Ouchi-Melo, L. S.', '10.1/b'),
                ref('Menin, M., L. d. S. Melo', '10.1/c'),
                ref('Santos, D. L., Santos, D. F.', '10.1/d'),
            ]},
            'internal_oral': {'refs': [ref('Candioti, M. F. V.', '10.1/f')]},
            'chondrocranium': {'refs': [ref('Vera Candioti, F.', '10.1/e'),
                                        ref('Vera Candioti, F.', '10.1/E')]},  # mesmo DOI, outra caixa
        }]}
        aliases = {'Melo, LSO': 'Ouchi-Melo, L', 'Candioti, F': 'Vera-Candioti, M',
                   'Vera-Candioti, F': 'Vera-Candioti, M', 'Candioti, M': 'Vera-Candioti, M'}
        G, refs = b.build_graph(data, aliases, frozenset({'Santos, D'}))
        self.assertEqual(G.nodes['Ouchi-Melo, L']['papers'], 2)
        self.assertEqual(G.nodes['Melo, L']['papers'], 1)         # Lizane fica separada
        self.assertIn('Santos, DL', G.nodes)
        self.assertIn('Santos, DF', G.nodes)
        self.assertEqual(G.nodes['Vera-Candioti, M']['papers'], 2)  # 10.1/e e 10.1/E = 1 ref
        self.assertEqual(G.nodes['Vera-Candioti, M']['name'], 'Vera Candioti, F')

    def test_aliases_file_is_consistent(self):
        import build_coauthor_network as b
        aliases, two, disp, given = b.load_aliases()
        for v, c in aliases.items():
            # c == v é permitido: separa uma forma (iniciais completas) num nó próprio
            if c != v:
                self.assertTrue(c not in aliases or aliases[c] == c,
                                f'{v} -> {c}, mas {c} também é variante')


if __name__ == '__main__':
    unittest.main()
