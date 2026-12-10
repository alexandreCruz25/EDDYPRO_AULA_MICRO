# -*- coding: utf-8 -*-
"""
Copia os graficos (.png) para uma pasta so de figuras, organizada por
origem e periodo:

  09_FIGURAS/
    01_EDDYPRO/
      CHUVOSO/                    <- 08_RESULTADOS_PYTHON/EDDYPRO/CHUVOSO/figuras
      SECO/                       <- 08_RESULTADOS_PYTHON/EDDYPRO/SECO/figuras
      COMPARACAO_CHUVOSO_x_SECO/  <- 08_RESULTADOS_PYTHON/EDDYPRO/COMPARACAO
    02_DADOS_BRUTOS_10HZ_SIMPLES/
      CHUVOSO/                    <- 08_RESULTADOS_PYTHON/ASC_10HZ_SIMPLES/CHUVOSO/figuras
      SECO/                       <- 08_RESULTADOS_PYTHON/ASC_10HZ_SIMPLES/SECO/figuras

Os arquivos sao COPIADOS: os originais continuam onde os scripts os salvam
(nada quebra). Rode de novo sempre que gerar ou refizer um grafico; as
copias antigas com o mesmo nome sao substituidas.
"""

import shutil
import sys
from pathlib import Path

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    sys.path.insert(0, str(Path.cwd()))

from config import RAIZ, PASTA_SAIDA, PASTA_SAIDA_ASC_SIMPLES

PASTA_FIGURAS = RAIZ / '09_FIGURAS'

# destino (dentro de 09_FIGURAS) -> pasta de origem
ORIGENS = {
    '01_EDDYPRO/CHUVOSO': PASTA_SAIDA / 'CHUVOSO' / 'figuras',
    '01_EDDYPRO/SECO': PASTA_SAIDA / 'SECO' / 'figuras',
    '01_EDDYPRO/COMPARACAO_CHUVOSO_x_SECO': PASTA_SAIDA / 'COMPARACAO',
    '02_DADOS_BRUTOS_10HZ_SIMPLES/CHUVOSO': PASTA_SAIDA_ASC_SIMPLES / 'CHUVOSO' / 'figuras',
    '02_DADOS_BRUTOS_10HZ_SIMPLES/SECO': PASTA_SAIDA_ASC_SIMPLES / 'SECO' / 'figuras',
}

total = 0
for destino, origem in ORIGENS.items():
    pasta = PASTA_FIGURAS / destino
    pasta.mkdir(parents=True, exist_ok=True)
    figuras = sorted(origem.glob('*.png')) if origem.exists() else []
    for fig in figuras:
        shutil.copy2(fig, pasta / fig.name)
    total += len(figuras)
    print(f'{destino:45s} {len(figuras):3d} figuras')

print(f'\nTotal: {total} figuras copiadas para {PASTA_FIGURAS}')
