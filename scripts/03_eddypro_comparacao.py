# -*- coding: utf-8 -*-
"""
Etapa 4 - Comparacao entre os periodos CHUVOSO e SECO (dados do EddyPro)

Le as tabelas ja salvas nas etapas 2 e 3 (nao reprocessa nada):
  08_RESULTADOS_PYTHON/EDDYPRO/<PERIODO>/tabelas/03_ciclo_diario_30min.csv
Saidas em 08_RESULTADOS_PYTHON/EDDYPRO/COMPARACAO/

Subetapas
  4.1 Ciclos diarios lado a lado (mesma escala)   <- feita
      a) 3 paineis (H, LE, Tau)
      b) H e LE juntos + Tau

Rode celula por celula (#%%) no Spyder ou no VS Code.
"""

#%% 0. Bibliotecas e configuracoes

import sys
from pathlib import Path

import matplotlib.pyplot as plt

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    sys.path.insert(0, str(Path.cwd()))

from config import (PASTA_SAIDA, ROTULOS, CORES_LINHA, TITULO_COLUNA,
                    LIMITES_COMPARACAO_3PAINEIS, LIMITES_COMPARACAO_ENERGIA,
                    DESTAQUE_CHUVOSO)
from funcoes_eddypro import ler_ciclo_csv, plot_comparacao_ciclo

PASTA_COMP = PASTA_SAIDA / 'COMPARACAO'
PASTA_COMP.mkdir(parents=True, exist_ok=True)

#%% 4.1 Ler os ciclos diarios ja calculados (media, dp, mediana, ...)

ciclos = {per: ler_ciclo_csv(PASTA_SAIDA / per / 'tabelas' / '03_ciclo_diario_30min.csv')
          for per in ('CHUVOSO', 'SECO')}
for per, t in ciclos.items():
    print(per, t.shape)

#%% 4.1a Ciclos diarios lado a lado - 3 paineis (H, LE, Tau)

fig = plot_comparacao_ciclo(
    ciclos, TITULO_COLUNA, CORES_LINHA, ROTULOS,
    titulo='Campina - Diurnal Cycle: Wet x Dry season (mean, EddyPro, flag 2 removed)',
    arquivo=PASTA_COMP / '01_ciclo_diario_chuvoso_x_seco_3paineis.png',
    versao='3paineis', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_3PAINEIS,
    destaques={'CHUVOSO': DESTAQUE_CHUVOSO})
plt.show()

#%% 4.1b Ciclos diarios lado a lado - H e LE juntos + Tau

fig = plot_comparacao_ciclo(
    ciclos, TITULO_COLUNA, CORES_LINHA, ROTULOS,
    titulo='Campina - Diurnal Cycle: Wet x Dry season (mean, EddyPro, flag 2 removed)',
    arquivo=PASTA_COMP / '02_ciclo_diario_chuvoso_x_seco_H_LE_juntos.png',
    versao='energia', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_ENERGIA,
    destaques={'CHUVOSO': DESTAQUE_CHUVOSO})
plt.show()
