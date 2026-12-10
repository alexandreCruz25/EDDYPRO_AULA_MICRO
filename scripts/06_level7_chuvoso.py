# -*- coding: utf-8 -*-
"""
Etapa 6 - Saida de alta frequencia do EddyPro, Level 7: periodo CHUVOSO

Desafio da aula (ultimo slide): ciclo diario de H, LE e fluxo de momento
usando a saida do EddyPro nivel 07 e os dados brutos asc 10 Hz.

O Level 7 ja vem em FLUTUACOES de 10 Hz (picos, crosswind, angulo de ataque,
rotacao dupla, time lag e media em bloco ja aplicados pelo EddyPro). Aqui so
se calculam as covariancias e os fluxos de cada meia hora; rho, cp e a
temperatura do ar (para o Lv) vem do Full Output da mesma meia hora.

Celulas:
  L7.1 Leitura e conferencia de um arquivo (tabela 01)
  L7.2 Ligacao com o Full Output (mesma meia hora)
  L7.3 Covariancias e fluxos do arquivo de exemplo + validacao (tabela 02)
  L7.4 Todos os arquivos -> tabela de 30 min (tabelas 03-04 e etapas/)
  L7.5 Controle de qualidade pelas flags do EddyPro (tabela 05)
  L7.6 Series temporais e ciclo diario (figuras 01-05, tabela 06)
  L7.7 Comparacao: Level 7 x asc 10 Hz (simples) x Full Output
       (tabela 07, figuras 06-07)

Rode celula por celula (#%%) no Spyder ou no VS Code.
"""

#%% L7.0 Bibliotecas e configuracoes

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    sys.path.insert(0, str(Path.cwd()))

from config import (PASTA_LEVEL7, FULL_OUTPUT, pasta_saida_level7,
                    LATITUDE, LONGITUDE, FUSO_LOCAL)
from funcoes_eddypro import ler_full_output
from funcoes_level7 import (ler_level7, tabela_colunas_l7, fim_pelo_nome_l7,
                            fluxos_level7)

PERIODO = 'CHUVOSO'
PASTA_TAB = pasta_saida_level7(PERIODO, 'tabelas')
PASTA_FIG = pasta_saida_level7(PERIODO, 'figuras')

pd.set_option('display.width', 200)
pd.set_option('display.max_columns', 40)

arquivos = sorted(PASTA_LEVEL7[PERIODO].glob('*_raw_dataset_*.txt'))
print(f'{PERIODO}: {len(arquivos)} arquivos do Level 7')
if arquivos:
    print('  primeiro:', arquivos[0].name)
    print('  ultimo:  ', arquivos[-1].name)

#%% L7.1 Leitura e conferencia de um arquivo
# Mesmo intervalo do exemplo dos dados asc: 04/03, 10:00-10:30 local
# (14:00-14:30 UTC). O nome do arquivo marca o FIM do intervalo.

exemplo = PASTA_LEVEL7[PERIODO] / '20260304-1430_raw_dataset_2026-12-07T102728_adv.txt'
df_l7, aus_l7 = ler_level7(exemplo)

colunas_l7 = tabela_colunas_l7(df_l7, aus_l7)
print(colunas_l7.round(4).to_string(index=False))
colunas_l7.to_csv(PASTA_TAB / '01_colunas_level7_arquivo_exemplo.csv',
                  index=False, encoding='utf-8-sig')

#%% L7.2 Ligacao com o Full Output (mesma meia hora)

eddypro, _ = ler_full_output(FULL_OUTPUT[PERIODO])
fim_utc = fim_pelo_nome_l7(exemplo)
ep = eddypro.loc[eddypro['datetime_utc'] == fim_utc].iloc[0]
print(f'Intervalo: fim em {fim_utc} (UTC) = {fim_utc.tz_convert(FUSO_LOCAL)} (local)')
print(ep[['air_density', 'air_heat_capacity', 'air_temperature',
          'qc_H', 'qc_LE', 'qc_Tau']].to_string())

#%% L7.3 Covariancias e fluxos do arquivo de exemplo + validacao
# O H e o LE do Level 7 devem bater com un_H e un_LE do EddyPro (fluxos
# antes das correcoes espectrais, WPL e de umidade na T sonica).
# Tau: o EddyPro usa as DUAS componentes da tensao, rho*raiz(u'w'^2 + v'w'^2),
# com o sinal de u'w'. A folha usa so rho*u'w'. As duas aparecem na tabela.

flx = fluxos_level7(df_l7, ep['air_density'], ep['air_heat_capacity'],
                    ep['air_temperature'])
validacao = pd.DataFrame({
    'fluxo': ['H (W/m2)', 'LE (W/m2)', 'Tau (N/m2) - u_w e v_w (como o EddyPro)',
              'Tau (N/m2) - so u_w (como a folha)'],
    'level7_este_calculo': [flx['H (W/m2)'], flx['LE (W/m2)'], flx['Tau (N/m2)'],
                            flx['Tau_so_uw (N/m2)']],
    'eddypro_sem_correcoes_un': [ep['un_H'], ep['un_LE'], ep['un_Tau'], ep['un_Tau']],
    'eddypro_final': [ep['H'], ep['LE'], ep['Tau'], ep['Tau']],
})
validacao['dif_%_vs_un'] = 100 * (validacao['level7_este_calculo'] /
                                  validacao['eddypro_sem_correcoes_un'] - 1)
validacao['dif_%_vs_final'] = 100 * (validacao['level7_este_calculo'] /
                                     validacao['eddypro_final'] - 1)
print(pd.Series(flx).to_string())
print()
print(validacao.round(3).to_string(index=False))
validacao.round(6).to_csv(PASTA_TAB / '02_validacao_arquivo_exemplo.csv',
                          index=False, encoding='utf-8-sig')

#%% L7.4 Todos os arquivos -> tabela de 30 min

from funcoes_level7 import processar_pasta_level7, ETAPAS_TABELA_L7
from funcoes_asc import dividir_por_etapa

print(f'Processando {len(arquivos)} arquivos...')
fluxos_30min, erros = processar_pasta_level7(arquivos, eddypro)
print(f'\nLinhas na tabela: {len(fluxos_30min)}   Arquivos com erro: {len(erros)}')
if len(erros):
    print(erros.to_string(index=False))

fluxos_30min.to_csv(PASTA_TAB / '03_fluxos_30min_level7.csv', index=False,
                    encoding='utf-8-sig')
erros.to_csv(PASTA_TAB / '04_arquivos_com_erro.csv', index=False,
             encoding='utf-8-sig')

PASTA_ETAPAS = PASTA_TAB / 'etapas'
PASTA_ETAPAS.mkdir(exist_ok=True)
for nome, tab in dividir_por_etapa(fluxos_30min, ETAPAS_TABELA_L7).items():
    tab.to_csv(PASTA_ETAPAS / nome, index=False, encoding='utf-8-sig')
print('Tabelas salvas em:', PASTA_TAB)

#%% L7.5 Controle de qualidade pelas flags do EddyPro
# O Level 7 nao tem flags proprias: cada fluxo usa a flag do EddyPro da
# mesma meia hora (qc_H, qc_LE, qc_Tau). Flag 2 -> NaN.

from config import ROTULOS, NOME_PERIODO, CORES_FLAG, NOMES_FLAG, LIMITES_ZOOM
from funcoes_eddypro import (elevacao_solar, remover_por_flag, resumo_fluxos,
                             plot_serie_flags)

t30 = pd.read_csv(PASTA_TAB / '03_fluxos_30min_level7.csv')
fim = pd.to_datetime(t30['date_utc'] + ' ' + t30['time_start_utc']).dt.tz_localize('UTC') \
    + pd.Timedelta(minutes=30)
serie_l7 = pd.DataFrame({
    'H': t30['H (W/m2)'].values,
    'LE': t30['LE (W/m2)'].values,
    'Tau': t30['Tau (N/m2)'].values,
    'qc_H': t30['qc_H'].values,
    'qc_LE': t30['qc_LE'].values,
    'qc_Tau': t30['qc_Tau'].values,
}, index=pd.DatetimeIndex(fim).tz_convert(FUSO_LOCAL))
meio = fim - pd.Timedelta(minutes=15)
serie_l7['dia'] = (np.asarray(elevacao_solar(meio, LATITUDE, LONGITUDE)) > 0).astype(int)

FLUXOS_L7 = {'H': 'qc_H', 'LE': 'qc_LE', 'Tau': 'qc_Tau'}
serie_l7_sem2, removidos = remover_por_flag(serie_l7, FLUXOS_L7, flags_removidas=(2,))
print('Valores removidos (flag 2):')
print(removidos.round(1))

unidades = {'H': 'W/m2', 'LE': 'W/m2', 'Tau': 'N/m2'}
colunas_est = ['n_validos', 'min', 'p05', 'p25', 'mediana', 'media',
               'p75', 'p95', 'max']
comparacao_est = pd.concat(
    {'sem filtro': resumo_fluxos(serie_l7, FLUXOS_L7, unidades)[colunas_est],
     'sem flag 2': resumo_fluxos(serie_l7_sem2, FLUXOS_L7, unidades)[colunas_est]},
    axis=0).swaplevel().sort_index(level=0, sort_remaining=False)
print(comparacao_est.round(2))
comparacao_est.round(4).to_csv(PASTA_TAB / '05_estatisticas_sem_flag2_level7.csv',
                               encoding='utf-8-sig')

#%% L7.6 Series temporais e ciclo diario (media +/- desvio padrao, sem flag 2)

from config import CORES_LINHA, LIMITES_FINAL, LIMITES_CICLO_CHUVOSO, \
    LIMITES_CICLO_ENERGIA_CHUVOSO
from funcoes_eddypro import (plot_serie_linhas, ciclo_diario, plot_ciclo_diario,
                             plot_ciclo_diario_energia, achatar_colunas,
                             salvar_csv)

nome = NOME_PERIODO[PERIODO]
fig = plot_serie_flags(
    serie_l7, FLUXOS_L7, ROTULOS, CORES_FLAG, NOMES_FLAG,
    titulo=f'Campina - {nome} - EddyPro Level 7 fluxes (no filter, zoomed scale)',
    arquivo=PASTA_FIG / '01_serie_temporal_flags_level7.png', limites=LIMITES_ZOOM)
plt.show()

cores_restantes = {f: c for f, c in CORES_FLAG.items() if f != 2}
fig = plot_serie_flags(
    serie_l7_sem2, FLUXOS_L7, ROTULOS, cores_restantes, NOMES_FLAG,
    titulo=f'Campina - {nome} - EddyPro Level 7 fluxes (flag 2 removed)',
    arquivo=PASTA_FIG / '02_serie_temporal_sem_flag2_level7.png', limites=LIMITES_ZOOM)
plt.show()

fig = plot_serie_linhas(
    serie_l7_sem2, FLUXOS_L7, ROTULOS, CORES_LINHA,
    titulo=f'Campina - {nome} - EddyPro Level 7 fluxes (flag 2 removed)',
    arquivo=PASTA_FIG / '03_serie_temporal_final_level7.png',
    limites=LIMITES_FINAL, ligar_falhas=False)
plt.show()

FLUXOS_LISTA = ['H', 'LE', 'Tau']
ciclo_l7 = ciclo_diario(serie_l7_sem2, FLUXOS_LISTA)
print(ciclo_l7[FLUXOS_LISTA].round(2).to_string())

titulo = f'Campina - {nome} - Diurnal Cycle (mean, EddyPro Level 7, flag 2 removed)'
fig = plot_ciclo_diario(
    ciclo_l7, FLUXOS_LISTA, ROTULOS, CORES_LINHA, titulo=titulo,
    arquivo=PASTA_FIG / '04_ciclo_diario_level7.png',
    estatistica='media', faixa='dp', limites=LIMITES_CICLO_CHUVOSO)
plt.show()

fig = plot_ciclo_diario_energia(
    ciclo_l7, CORES_LINHA, titulo=titulo,
    arquivo=PASTA_FIG / '05_ciclo_diario_H_LE_juntos_level7.png',
    estatistica='media', faixa='dp', limites=LIMITES_CICLO_ENERGIA_CHUVOSO)
plt.show()

salvar_csv(achatar_colunas(ciclo_l7), PASTA_TAB / '06_ciclo_diario_30min_level7.csv')

#%% L7.7 Comparacao: Level 7 x asc 10 Hz (simples) x Full Output
# a) meia hora a meia hora (sem flag 2 do EddyPro em cada fluxo)
# b) ciclos diarios lado a lado, mesma escala

from config import PASTA_SAIDA, LIMITES_COMPARACAO_3PAINEIS, \
    LIMITES_COMPARACAO_ENERGIA, pasta_saida_asc
from funcoes_eddypro import ler_ciclo_csv, plot_comparacao_ciclo
from funcoes_level7 import estatisticas_pareadas

# a) estatisticas
asc = pd.read_csv(pasta_saida_asc(PERIODO, 'tabelas', versao='simples') /
                  '01_fluxos_30min_simples.csv')
asc = asc.rename(columns={'H (W/m2)': 'H_asc', 'LE (W/m2)': 'LE_asc',
                          'Tau_conv_eddypro (N/m2)': 'Tau_asc'})
juntos = t30.merge(asc[['date_utc', 'time_start_utc', 'H_asc', 'LE_asc', 'Tau_asc']],
                   on=['date_utc', 'time_start_utc'], how='left')

linhas = []
for var, flag, col_l7, col_un, col_fin in [
        ('H', 'qc_H', 'H (W/m2)', 'H_eddypro_sem_correcoes_un_H (W/m2)', 'H_eddypro_final (W/m2)'),
        ('LE', 'qc_LE', 'LE (W/m2)', 'LE_eddypro_sem_correcoes_un_LE (W/m2)', 'LE_eddypro_final (W/m2)'),
        ('Tau', 'qc_Tau', 'Tau (N/m2)', 'Tau_eddypro_sem_correcoes_un_Tau (N/m2)', 'Tau_eddypro_final (N/m2)')]:
    ok = juntos[flag] < 2
    for nome_par, x, y in [
            ('Level 7 x EddyPro final', juntos[col_l7], juntos[col_fin]),
            ('Level 7 x EddyPro sem correcoes (un_)', juntos[col_l7], juntos[col_un]),
            ('asc 10 Hz simples x EddyPro final', juntos[f'{var}_asc'], juntos[col_fin]),
            ('asc 10 Hz simples x Level 7', juntos[f'{var}_asc'], juntos[col_l7])]:
        linhas.append({'fluxo': var, 'comparacao': nome_par,
                       **estatisticas_pareadas(x[ok], y[ok])})
estat_comp = pd.DataFrame(linhas)
print('Meia hora a meia hora (sem flag 2 do EddyPro; x = primeiro, y = segundo):')
print(estat_comp.round(3).to_string(index=False))
estat_comp.round(4).to_csv(PASTA_TAB / '07_comparacao_level7_asc_eddypro.csv',
                           index=False, encoding='utf-8-sig')

# b) ciclos lado a lado
ciclo_asc = ler_ciclo_csv(pasta_saida_asc(PERIODO, 'tabelas', versao='simples') /
                          '06_ciclo_diario_30min_simples.csv')
ciclo_ep = ler_ciclo_csv(PASTA_SAIDA / PERIODO / 'tabelas' / '03_ciclo_diario_30min.csv')
ciclos_comp = {'LEVEL7': ciclo_l7, 'ASC': ciclo_asc, 'EDDYPRO': ciclo_ep}
titulos_comp = {'LEVEL7': 'EddyPro Level 7 (flag 2 removed)',
                'ASC': 'Raw asc 10 Hz (no QC)',
                'EDDYPRO': 'EddyPro Full Output (flag 2 removed)'}
titulo = f'Campina - {nome} - Diurnal Cycle: Level 7 x asc 10 Hz x Full Output (mean)'

fig = plot_comparacao_ciclo(
    ciclos_comp, titulos_comp, CORES_LINHA, ROTULOS, titulo=titulo,
    arquivo=PASTA_FIG / '06_ciclo_diario_level7_asc_eddypro_3paineis.png',
    versao='3paineis', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_3PAINEIS)
plt.show()

fig = plot_comparacao_ciclo(
    ciclos_comp, titulos_comp, CORES_LINHA, ROTULOS, titulo=titulo,
    arquivo=PASTA_FIG / '07_ciclo_diario_level7_asc_eddypro_H_LE_juntos.png',
    versao='energia', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_ENERGIA)
plt.show()
