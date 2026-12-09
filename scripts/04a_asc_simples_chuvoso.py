# -*- coding: utf-8 -*-
"""
Etapa 5 (VERSAO SIMPLES) - Fluxos de 30 min a partir dos dados brutos de
10 Hz (.asc) do periodo CHUVOSO, sem controle de qualidade.

Para cada arquivo .asc (30 min):
  1) leitura
  2) -9999 -> NaN (codigo de 'sem dado'; nao e controle de qualidade)
  3) rotacao dupla (u alinhado ao vento medio; v e w medios = 0)
  4) theta (com T sonica), e, q, medias de 30 min e flutuacoes
  5) covariancias e fluxos pela folha de equacoes:
       H = rho cp cov(w, theta)
       LE = rho Lv cov(w, q)
       Tau = -rho cov(u, w)   (folha)  e  rho cov(u, w) (convencao EddyPro)

Celulas:
  S1 Lista de arquivos
  S2 Teste com um arquivo
  S3 Todos os arquivos -> tabela de 30 min (+ salvar CSV)
  S3b Tabela de 30 min separada por etapa do calculo (tabelas/etapas)
  S4 Estatisticas dos fluxos do periodo e resumo dos -9999
  S5 Ciclo diario (media +/- desvio padrao), SEM filtro (todas as meias horas)
  S6 Comparacao com o EddyPro: ciclos lado a lado (mesma escala)
  S7 Serie temporal dos dados brutos de 10 Hz (periodo inteiro)

As funcoes estao em funcoes_asc.py (as mesmas da versao completa).
Rode celula por celula (#%%) no Spyder ou no VS Code.
"""

#%% S0. Bibliotecas e configuracoes

import sys
from pathlib import Path

import pandas as pd

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:                       # rodando celula por celula
    sys.path.insert(0, str(Path.cwd()))

from config import PASTA_ASC, pasta_saida_asc
from funcoes_asc import processar_arquivo_simples, processar_pasta

PERIODO = 'CHUVOSO'
PASTA_TAB = pasta_saida_asc(PERIODO, 'tabelas', versao='simples')

pd.set_option('display.width', 200)
pd.set_option('display.max_columns', 40)

#%% S1. Lista de arquivos .asc do periodo

arquivos = sorted(PASTA_ASC[PERIODO].glob('*.asc'))
print(f'{PERIODO}: {len(arquivos)} arquivos .asc')
if arquivos:
    print('  primeiro:', arquivos[0].name)
    print('  ultimo:  ', arquivos[-1].name)

#%% S2. Teste com um arquivo (o mesmo exemplo da versao completa)

exemplo = PASTA_ASC[PERIODO] / '2026-03-04T140000_smart3-00278.asc'
linha = processar_arquivo_simples(exemplo)
print(pd.Series(linha).to_string())

#%% S3. Todos os arquivos -> tabela de 30 min

print(f'Processando {len(arquivos)} arquivos...')
fluxos_30min, erros = processar_pasta(arquivos)

print(f'\nLinhas na tabela: {len(fluxos_30min)}   Arquivos com erro: {len(erros)}')
if len(erros):
    print(erros.to_string(index=False))

fluxos_30min.to_csv(PASTA_TAB / '01_fluxos_30min_simples.csv', index=False,
                    encoding='utf-8-sig')
erros.to_csv(PASTA_TAB / '02_arquivos_com_erro.csv', index=False,
             encoding='utf-8-sig')
print('Tabelas salvas em:', PASTA_TAB)

print(fluxos_30min[['date_local', 'time_start_local', 'H (W/m2)',
                    'LE (W/m2)', 'Tau_folha (N/m2)']].describe().round(2))

#%% S3b. Tabela de 30 min separada por etapa do calculo
# Le a tabela salva na S3 (nao precisa rodar o laco de novo) e salva uma
# tabela por etapa em tabelas/etapas/:
#   01 dado ausente (-9999)   02 rotacao dupla   03 medias dos 30 min
#   04 covariancias           05 propriedades do ar (rho, cp, Lv)
#   06 fluxos (H, LE, Tau, u*)

from funcoes_asc import dividir_por_etapa

PASTA_ETAPAS = PASTA_TAB / 'etapas'
PASTA_ETAPAS.mkdir(exist_ok=True)

t30 = pd.read_csv(PASTA_TAB / '01_fluxos_30min_simples.csv')
for nome, tab in dividir_por_etapa(t30).items():
    tab.to_csv(PASTA_ETAPAS / nome, index=False, encoding='utf-8-sig')
    print(f'  {nome}: {tab.shape[0]} linhas x {tab.shape[1]} colunas')
print('Tabelas salvas em:', PASTA_ETAPAS)

#%% S4. Estatisticas dos fluxos do periodo e resumo dos dados ausentes (-9999)

from funcoes_eddypro import resumo_fluxos

colunas_fluxo = ['H (W/m2)', 'LE (W/m2)', 'Tau_folha (N/m2)',
                 'Tau_conv_eddypro (N/m2)', 'u_star (m/s)']
unidades = {c: c[c.index('(') + 1:-1] for c in colunas_fluxo}
estat = resumo_fluxos(fluxos_30min, colunas_fluxo, unidades)
print(estat.round(3).to_string())
estat.round(4).to_csv(PASTA_TAB / '03_estatisticas_fluxos_simples.csv',
                      encoding='utf-8-sig')

# Dados ausentes (-9999) em todos os arquivos
col_aus = [c for c in fluxos_30min.columns if c.startswith('n_-9999_')]
resumo_aus = pd.DataFrame({
    'arquivos_com_-9999': (fluxos_30min[col_aus] > 0).sum(),
    'total_de_registros_-9999': fluxos_30min[col_aus].sum(),
    'maximo_num_arquivo': fluxos_30min[col_aus].max(),
}).rename_axis('variavel')
print('\nDados ausentes (-9999) no periodo:')
print(resumo_aus.to_string())
resumo_aus.to_csv(PASTA_TAB / '04_resumo_ausentes_-9999.csv',
                  encoding='utf-8-sig')

com_aus = fluxos_30min.loc[fluxos_30min['n_ausentes_-9999'] > 0,
                           ['arquivo', 'date_local', 'time_start_local',
                            'n_ausentes_-9999', 'percentual_ausente']]
print(f'\nIntervalos com algum -9999: {len(com_aus)}')
print(com_aus.to_string(index=False))
com_aus.to_csv(PASTA_TAB / '05_intervalos_com_-9999.csv', index=False,
               encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)

#%% S5. Ciclo diario - media +/- 1 desvio padrao, SEM filtro
# Usa a tabela salva na S3 (nao precisa rodar o laco de novo).
# Todas as meias horas entram, inclusive as com problema (ex.: 08/03 07:30),
# para comparar com o ciclo do EddyPro.
# Tau na convencao do EddyPro (rho*cov(u,w), negativo), para ficar
# comparavel com os graficos das etapas 2 e 3.

import numpy as np
import matplotlib.pyplot as plt

from config import (LATITUDE, LONGITUDE, FUSO_LOCAL, ROTULOS, CORES_LINHA,
                    NOME_PERIODO, LIMITES_CICLO_CHUVOSO,
                    LIMITES_CICLO_ENERGIA_CHUVOSO)
from funcoes_eddypro import (elevacao_solar, ciclo_diario, plot_ciclo_diario,
                             plot_ciclo_diario_energia, achatar_colunas,
                             salvar_csv)

PASTA_FIG = pasta_saida_asc(PERIODO, 'figuras', versao='simples')

t30 = pd.read_csv(PASTA_TAB / '01_fluxos_30min_simples.csv')
inicio_utc = pd.to_datetime(t30['date_utc'] + ' ' + t30['time_start_utc']).dt.tz_localize('UTC')
fim_utc = inicio_utc + pd.Timedelta(minutes=30)

# Mesmo formato da tabela do EddyPro: indice = FIM do intervalo (hora local)
serie = pd.DataFrame({
    'H': t30['H (W/m2)'].values,
    'LE': t30['LE (W/m2)'].values,
    'Tau': t30['Tau_conv_eddypro (N/m2)'].values,
}, index=pd.DatetimeIndex(fim_utc).tz_convert(FUSO_LOCAL))
meio = inicio_utc + pd.Timedelta(minutes=15)
serie['dia'] = (np.asarray(elevacao_solar(meio, LATITUDE, LONGITUDE)) > 0).astype(int)

FLUXOS_SIMPLES = ['H', 'LE', 'Tau']
ciclo_simples = ciclo_diario(serie, FLUXOS_SIMPLES)
print(ciclo_simples[FLUXOS_SIMPLES].round(2).to_string())

titulo = (f'Campina - {NOME_PERIODO[PERIODO]} - Diurnal Cycle '
          '(mean, raw 10 Hz, no QC)')
fig = plot_ciclo_diario(
    ciclo_simples, FLUXOS_SIMPLES, ROTULOS, CORES_LINHA, titulo=titulo,
    arquivo=PASTA_FIG / '01_ciclo_diario_simples.png',
    estatistica='media', faixa='dp', limites=LIMITES_CICLO_CHUVOSO)
plt.show()

fig = plot_ciclo_diario_energia(
    ciclo_simples, CORES_LINHA, titulo=titulo,
    arquivo=PASTA_FIG / '02_ciclo_diario_H_LE_juntos_simples.png',
    estatistica='media', faixa='dp', limites=LIMITES_CICLO_ENERGIA_CHUVOSO)
plt.show()

salvar_csv(achatar_colunas(ciclo_simples),
           PASTA_TAB / '06_ciclo_diario_30min_simples.csv')

#%% S6. Comparacao com o EddyPro - ciclos diarios lado a lado (mesma escala)
# Esquerda: dados brutos 10 Hz, sem controle de qualidade (S5).
# Direita: EddyPro sem flag 2 (tabela salva na etapa 2).

from config import (PASTA_SAIDA, LIMITES_COMPARACAO_3PAINEIS,
                    LIMITES_COMPARACAO_ENERGIA, DESTAQUE_CHUVOSO)
from funcoes_eddypro import ler_ciclo_csv, plot_comparacao_ciclo

ciclo_eddypro = ler_ciclo_csv(PASTA_SAIDA / PERIODO / 'tabelas' /
                              '03_ciclo_diario_30min.csv')
ciclos_comp = {'SIMPLES': ciclo_simples, 'EDDYPRO': ciclo_eddypro}
titulos_comp = {'SIMPLES': 'Raw 10 Hz - this study (no QC)',
                'EDDYPRO': 'EddyPro (flag 2 removed)'}
titulo = (f'Campina - {NOME_PERIODO[PERIODO]} - Diurnal Cycle: '
          'raw 10 Hz x EddyPro (mean)')

fig = plot_comparacao_ciclo(
    ciclos_comp, titulos_comp, CORES_LINHA, ROTULOS, titulo=titulo,
    arquivo=PASTA_FIG / '03_ciclo_diario_simples_x_eddypro_3paineis.png',
    versao='3paineis', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_3PAINEIS,
    destaques={'EDDYPRO': DESTAQUE_CHUVOSO})
plt.show()

fig = plot_comparacao_ciclo(
    ciclos_comp, titulos_comp, CORES_LINHA, ROTULOS, titulo=titulo,
    arquivo=PASTA_FIG / '04_ciclo_diario_simples_x_eddypro_H_LE_juntos.png',
    versao='energia', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_ENERGIA,
    destaques={'EDDYPRO': DESTAQUE_CHUVOSO})
plt.show()


#%% S7. Serie temporal dos dados brutos de 10 Hz (periodo inteiro)
# Le de novo os .asc, um por vez, so com as 7 colunas do grafico (mais leve
# que a leitura completa). Unico tratamento: -9999 -> NaN, como no resto da
# versao simples. u, v e w sao os eixos do anemometro (sem rotacao: a
# rotacao muda a cada 30 min). Todos os registros aparecem, sem filtro.

import matplotlib.pyplot as plt

from config import NOME_PERIODO
from funcoes_asc import ler_serie_periodo, plot_serie_periodo

PASTA_FIG = pasta_saida_asc(PERIODO, 'figuras', versao='simples')

serie_10hz = ler_serie_periodo(arquivos)
print(f'{len(serie_10hz):,} registros de '
      f'{serie_10hz.index.min():%d/%m %H:%M} a {serie_10hz.index.max():%d/%m %H:%M}')

fig = plot_serie_periodo(
    serie_10hz, f'Campina - {NOME_PERIODO[PERIODO]} - Raw Data (10 Hz)',
    arquivo=PASTA_FIG / '05_serie_temporal_10hz.png')
plt.show()

del serie_10hz      # libera a memoria
