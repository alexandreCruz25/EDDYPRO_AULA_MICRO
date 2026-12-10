# -*- coding: utf-8 -*-
"""
Etapa 5 - Dados brutos de 10 Hz (.asc): periodo CHUVOSO (04 a 09/03/2026)

Subetapas (podem mudar ao longo do trabalho)
  5.1 Leitura e conferencia de um arquivo
      5.1a Leitura de todas as colunas (+ 3 tabelas CSV)   <- feita
      5.1b Regularidade e horario                          <- feita
      5.1c Diagnosticos                                    <- feita
      5.1d Estatisticas basicas                            <- feita
      5.1e Grafico das series de 10 Hz                     <- feita
  5.2 Controle de qualidade do 10 Hz (Sabbatini et al., 2018, Step 1), com os
      limites do projeto EddyPro da Campina (slides da aula):
      5.2a Dado ausente: -9999 -> NaN                      <- feita
      5.2b Diagnosticos e sinal do IRGA (so flags, sem remover dados)  <- feita
      5.2c Limites absolutos (u,v +-30; w +-5 m/s; Ts 10-50 C;
           H2O 5-60 mmol/mol)                              <- feita
      5.2d Remocao de picos (MAD, h = 7; flag 2 se > 5%)   <- feita
      5.2e Flag de completude (flag 2 se > 10% ausentes)   <- feita
      5.2f Interpolacao das falhas com menos de 3 registros   <- feita
           (depois de todas as remocoes, como no artigo)
  5.3 Rotacao dupla de coordenadas                         <- feita
  5.4 Variaveis por registro (theta com T sonica, e, q), medias e
      flutuacoes (media em bloco)                          <- feita
  5.5 Covariancias e fluxos H, LE e Tau + comparacao com o EddyPro  <- feita
  5.6 Todos os arquivos -> tabela de 30 min com flags de QC (tabelas 26-28)
  5.6b Serie temporal dos fluxos com os pontos coloridos pela flag (figuras 05-06)
  5.6c Boxplot por hora do dia, pontos pela flag e pelo dia (figuras 07a-07b)
  5.6d Serie temporal sem a flag 2 (figura 08, tabela 29)
  5.6e Serie temporal final sem a flag 2, linhas continuas (figura 09)
  5.7 Ciclo diario sem flag 2 (figuras 10-11, tabela 30)
  5.7b Ciclos lado a lado: simples x completo x EddyPro (figuras 12-13)

Rode celula por celula (#%%) no Spyder ou no VS Code.
"""

#%% 0. Bibliotecas e configuracoes

import sys
import time
from pathlib import Path

import pandas as pd

# permite importar config.py e funcoes_asc.py da pasta scripts/
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    sys.path.insert(0, str(Path.cwd()))

from config import PASTA_ASC, pasta_saida_asc
from funcoes_asc import (ler_asc, tabela_colunas, checar_regularidade,
                         analisar_diagnosticos, estatisticas_basicas,
                         colunas_numericas, plot_series_10hz,
                         tratar_ausentes, flags_diagnostico,
                         aplicar_limites_absolutos, interpolar_falhas_curtas,
                         remover_picos_mad, plot_despiking,
                         completude_e_balanco, rotacao_dupla, plot_rotacao,
                         variaveis_e_flutuacoes, plot_flutuacoes,
                         calcular_fluxos, comparar_com_eddypro)

PERIODO = 'CHUVOSO'

pd.set_option('display.width', 160)
pd.set_option('display.max_columns', 40)
pd.set_option('display.max_rows', 60)

#%% 5.1a Leitura de um arquivo (todas as colunas)

arquivos = sorted(PASTA_ASC[PERIODO].glob('*.asc'))
print('Arquivos .asc na pasta:', len(arquivos))

arquivo = PASTA_ASC[PERIODO] / '2026-03-04T140000_smart3-00278.asc'

inicio = time.perf_counter()
df, cabecalho = ler_asc(arquivo)
duracao = time.perf_counter() - inicio

print(f'\nArquivo: {arquivo.name}')
print(f'Tempo de leitura: {duracao:.2f} s')
print(f'Registros: {len(df)}   Colunas: {df.shape[1]} '
      f'({df.shape[1] - 2} originais + datetime_utc e datetime_local)')

print('\nCabecalho do instrumento:')
for chave, valor in cabecalho.items():
    print(f'  {chave:18s} {valor}')

print('\nColunas:')
print(tabela_colunas(df).to_string())

print('\nPrimeiras linhas:')
print(df.head().to_string())

#%% 5.1a Salvar o resultado em tabelas CSV

PASTA_TAB = pasta_saida_asc(PERIODO, 'tabelas')

# 1) Colunas do arquivo: grupo, descricao, unidade, uso na atividade
colunas = tabela_colunas(df)
colunas['primeiro_valor'] = colunas['primeiro_valor'].astype(str)
colunas.to_csv(PASTA_TAB / '01_colunas_arquivo_asc.csv', encoding='utf-8-sig')

# 2) Cabecalho do instrumento + resumo da leitura
resumo = dict(cabecalho)
resumo.update({
    'Arquivo': arquivo.name,
    'Registros': len(df),
    'Colunas originais': df.shape[1] - 2,
    'Inicio (UTC)': str(df['datetime_utc'].iloc[0]),
    'Fim (UTC)': str(df['datetime_utc'].iloc[-1]),
    'Inicio (local)': str(df['datetime_local'].iloc[0]),
    'Fim (local)': str(df['datetime_local'].iloc[-1]),
    'Tempo de leitura (s)': round(duracao, 3),
})
(pd.Series(resumo, name='valor').rename_axis('item')
   .to_csv(PASTA_TAB / '02_cabecalho_e_resumo_leitura.csv', encoding='utf-8-sig'))

# 3) Primeiras 20 linhas do arquivo, com todas as colunas
df.head(20).to_csv(PASTA_TAB / '03_primeiras_linhas_asc.csv', index=False,
                   encoding='utf-8-sig')

print('Tabelas salvas em:', PASTA_TAB)

#%% 5.1b Regularidade e horario

regularidade, passos, irregulares = checar_regularidade(df, arquivo)

print(regularidade.to_string(index=False))
print('\nPassos encontrados:')
print(passos.to_string(index=False))

regularidade.to_csv(PASTA_TAB / '04_regularidade_horario.csv', index=False,
                    encoding='utf-8-sig')
passos.to_csv(PASTA_TAB / '05_passos_tempo_e_sequencia.csv', index=False,
              encoding='utf-8-sig')
irregulares.to_csv(PASTA_TAB / '06_linhas_com_passo_irregular.csv',
                   index=False, encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)

#%% 5.1c Diagnosticos

diag_resumo, diag_7500, diag_ds, diag_outros = analisar_diagnosticos(df)

print(diag_resumo.to_string(index=False))
print('\nDiagnostic Value decodificado:')
print(diag_7500.to_string(index=False))
print('\nDS Diagnostic Value (registros com cada bit = 1):')
print(diag_ds.to_string(index=False))
print('\nDiagnostic Value 2 e Anemometer Diagnostics:')
print(diag_outros.to_string(index=False))

diag_resumo.to_csv(PASTA_TAB / '07_diagnosticos_resumo.csv', index=False,
                   encoding='utf-8-sig')
diag_7500.to_csv(PASTA_TAB / '08_diagnostic_value_decodificado.csv',
                 index=False, encoding='utf-8-sig')
diag_ds.to_csv(PASTA_TAB / '09_ds_diagnostic_value_bits.csv', index=False,
               encoding='utf-8-sig')
diag_outros.to_csv(PASTA_TAB / '10_diagnostic_value2_e_anemometro.csv',
                   index=False, encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)

#%% 5.1d Estatisticas basicas (os -9999 sao ignorados so neste calculo)

estat = estatisticas_basicas(df)
print(estat.round(4).to_string(index=False))

estat.round(4).to_csv(PASTA_TAB / '11_estatisticas_basicas.csv', index=False,
                      encoding='utf-8-sig')

# Registro: as mesmas estatisticas para TODAS as colunas numericas
estat_todas = estatisticas_basicas(df, colunas=colunas_numericas(df))
print('\nTodas as colunas numericas:')
print(estat_todas.round(4).to_string(index=False))
estat_todas.round(4).to_csv(PASTA_TAB / '12_estatisticas_todas_colunas.csv',
                            index=False, encoding='utf-8-sig')
print('\nTabela salva em:', PASTA_TAB)

#%% 5.1e Grafico das series de 10 Hz (u, v, w, T sonica, H2O)

PASTA_FIG = pasta_saida_asc(PERIODO, 'figuras')

inicio_local = df['datetime_local'].iloc[0]
titulo = (f"Raw 10 Hz data - Wet season, {inicio_local:%b %d, %Y}, "
          f"{inicio_local:%H:%M}-{inicio_local + pd.Timedelta(minutes=30):%H:%M} local")
fig = plot_series_10hz(df, titulo,
                       arquivo=PASTA_FIG / '01_series_10hz_arquivo_exemplo.png')

#%% 5.2a Dado ausente: -9999 -> NaN (a interpolacao fica para a 5.2f)
# df    = dado original (nao e alterado)
# df_qc = copia que vai passando pelas etapas do controle de qualidade

df_qc, ausentes_resumo, ausentes_blocos = tratar_ausentes(df)

print(ausentes_resumo.to_string(index=False))
print('\nFalhas encontradas:')
print(ausentes_blocos.to_string(index=False) if len(ausentes_blocos)
      else '  nenhuma')
n_ausentes_original = int(ausentes_resumo['n_NaN'].max())   # usado na 5.2e

ausentes_resumo.to_csv(PASTA_TAB / '13_qc_5.2a_dados_ausentes_resumo.csv',
                       index=False, encoding='utf-8-sig')
ausentes_blocos.to_csv(PASTA_TAB / '14_qc_5.2a_falhas_encontradas.csv',
                       index=False, encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)

#%% 5.2b Diagnosticos e sinal do IRGA -> flags do intervalo (nada e removido)

flags_qc = {}                      # flags do intervalo, preenchidas na 5.2
flags_5_2b, diag_flags_resumo = flags_diagnostico(df_qc)
flags_qc.update(flags_5_2b)

print(diag_flags_resumo.to_string(index=False))
diag_flags_resumo.to_csv(PASTA_TAB / '15_qc_5.2b_flags_diagnostico_sinal.csv',
                         index=False, encoding='utf-8-sig')
print('\nTabela salva em:', PASTA_TAB)

#%% 5.2c Limites absolutos (valores fora das faixas fisicas -> NaN)

df_qc, limites_resumo, flags_qc['flag_limites'] = aplicar_limites_absolutos(df_qc)

print(limites_resumo.to_string(index=False))
print('\nflag_limites do intervalo:', flags_qc['flag_limites'])
limites_resumo.to_csv(PASTA_TAB / '16_qc_5.2c_limites_absolutos.csv',
                      index=False, encoding='utf-8-sig')
print('Tabela salva em:', PASTA_TAB)

#%% 5.2d Remocao de picos (despiking por mediana e MAD, h = 7)

df_antes_picos = df_qc.copy()
df_qc, picos_resumo, picos, flags_qc['flag_picos'] = remover_picos_mad(df_qc)

print(picos_resumo.round(4).to_string(index=False))
print('\nflag_picos do intervalo:', flags_qc['flag_picos'])
picos_resumo.round(4).to_csv(PASTA_TAB / '17_qc_5.2d_despiking_mad.csv',
                             index=False, encoding='utf-8-sig')

titulo = (f"Despiking (median $\\pm$ 7 MAD/0.6745) - Wet season, "
          f"{inicio_local:%b %d, %Y}, {inicio_local:%H:%M}-"
          f"{inicio_local + pd.Timedelta(minutes=30):%H:%M} local")
fig = plot_despiking(df_antes_picos, picos_resumo, picos, titulo,
                     arquivo=PASTA_FIG / '02_despiking_arquivo_exemplo.png')

#%% 5.2e Completude do intervalo (flag) e balanco do controle de qualidade

flags_qc['flag_completude'], balanco_qc = completude_e_balanco(
    df_qc, ausentes_resumo, limites_resumo, picos_resumo)

print(balanco_qc.to_string(index=False))
print('\nflag_completude do intervalo:', flags_qc['flag_completude'])
print('Flags acumuladas:', flags_qc)
balanco_qc.to_csv(PASTA_TAB / '18_qc_5.2e_completude_e_balanco.csv',
                  index=False, encoding='utf-8-sig')
print('Tabela salva em:', PASTA_TAB)

#%% 5.2f Interpolacao das falhas com menos de 3 registros seguidos
# Feita depois de todas as remocoes (ausentes, limites e picos), como no
# artigo. Falhas com 3 ou mais registros continuam NaN.

df_qc, interp_resumo, interp_blocos = interpolar_falhas_curtas(df_qc)

print(interp_resumo.to_string(index=False))
print('\nFalhas apos o controle de qualidade:')
print(interp_blocos.to_string(index=False) if len(interp_blocos)
      else '  nenhuma')

interp_resumo.to_csv(PASTA_TAB / '19_qc_5.2f_interpolacao_resumo.csv',
                     index=False, encoding='utf-8-sig')
interp_blocos.to_csv(PASTA_TAB / '20_qc_5.2f_falhas_e_tratamento.csv',
                     index=False, encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)
# df_qc agora e o dado de 10 Hz limpo, pronto para a rotacao (5.3)

#%% 5.3 Rotacao dupla de coordenadas (u alinhado ao vento medio; v e w medios = 0)

df_rot, angulos_rot, rotacao_resumo = rotacao_dupla(df_qc)

print(f"alfa = {angulos_rot['alfa_graus']:.2f} graus   "
      f"beta = {angulos_rot['beta_graus']:.3f} graus\n")
print(rotacao_resumo.to_string(index=False))

saida = rotacao_resumo.copy()
for col in ['antes_da_rotacao', 'depois_da_rotacao']:
    saida[col] = [round(x, 6) + 0.0 if isinstance(x, float) else x
                  for x in saida[col]]
saida.to_csv(PASTA_TAB / '21_rotacao_dupla_5.3.csv', index=False,
             encoding='utf-8-sig')
print('\nTabela salva em:', PASTA_TAB)

# Figura da rotacao (vista de cima do vento horizontal de 10 Hz)
titulo = (f"Double rotation - Wet season, {inicio_local:%b %d, %Y}, "
          f"{inicio_local:%H:%M}-{inicio_local + pd.Timedelta(minutes=30):%H:%M} local")
fig = plot_rotacao(df_rot, angulos_rot, titulo,
                   arquivo=PASTA_FIG / '03_rotacao_dupla_arquivo_exemplo.png')

#%% 5.4 Variaveis de cada registro, medias de 30 min e flutuacoes
# theta calculada com a temperatura SONICA (como no artigo, Step 9)

df_f, medias_30min, flut_resumo = variaveis_e_flutuacoes(df_rot)

print('Medias de 30 min (usadas na 5.5):')
for k, v in medias_30min.items():
    print(f'  {k:28s} {v:.6g}')
print()
print(flut_resumo.to_string(index=False))

pd.Series(medias_30min, name='valor').rename_axis('media').to_csv(
    PASTA_TAB / '22_medias_30min_5.4.csv', encoding='utf-8-sig')
flut_resumo.to_csv(PASTA_TAB / '23_flutuacoes_5.4.csv', index=False,
                   encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)

titulo = (f"Turbulent fluctuations - Wet season, {inicio_local:%b %d, %Y}, "
          f"{inicio_local:%H:%M}-{inicio_local + pd.Timedelta(minutes=30):%H:%M} local")
zoom = (f'{inicio_local:%Y-%m-%d} 10:10:00', f'{inicio_local:%Y-%m-%d} 10:13:00')
fig = plot_flutuacoes(df_f, titulo, zoom=zoom,
                      arquivo=PASTA_FIG / '04_flutuacoes_arquivo_exemplo.png')

#%% 5.5 Covariancias e fluxos (H, LE, Tau) + comparacao com o EddyPro

fluxos, fluxos_resumo = calcular_fluxos(df_f, medias_30min)
print(fluxos_resumo.to_string(index=False))
fluxos_resumo.to_csv(PASTA_TAB / '24_fluxos_5.5.csv', index=False,
                     encoding='utf-8-sig')

# Mesmo intervalo no full_output do EddyPro (o EddyPro marca o FIM do
# intervalo, em UTC)
from config import FULL_OUTPUT
from funcoes_eddypro import ler_full_output
eddypro, _ = ler_full_output(FULL_OUTPUT[PERIODO])
fim_utc = df['datetime_utc'].iloc[0].floor('30min') + pd.Timedelta(minutes=30)
linha_ep = eddypro[eddypro['datetime_utc'] == fim_utc].iloc[0]

comparacao = comparar_com_eddypro(fluxos, medias_30min, linha_ep)
print('\nNosso calculo x EddyPro (mesmos 30 min):')
print(comparacao.round(4).to_string(index=False))
comparacao.round(6).to_csv(PASTA_TAB / '25_comparacao_eddypro_5.5.csv',
                           index=False, encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)


#%% 5.6 Todos os arquivos do periodo -> tabela de 30 min com flags de QC
# Aplica 5.2a a 5.5 a cada arquivo, um por vez (le, calcula, guarda uma
# linha, descarta), como na versao simples. As flags de cada teste viram
# colunas; flag_geral = a maior delas. Nenhuma meia hora e removida aqui:
# o filtro pela flag entra so no ciclo diario (5.7).

from funcoes_asc import (processar_arquivo_completo, processar_pasta,
                         dividir_por_etapa, ETAPAS_TABELA_COMPLETA,
                         resumo_flags)

arquivos = sorted(PASTA_ASC[PERIODO].glob('*.asc'))
print(f'Processando {len(arquivos)} arquivos...')
fluxos_30min, erros = processar_pasta(arquivos, processar_arquivo_completo)
print(f'\nLinhas na tabela: {len(fluxos_30min)}   '
      f'Arquivos com erro: {len(erros)}')
if len(erros):
    print(erros.to_string(index=False))

fluxos_30min.to_csv(PASTA_TAB / '26_fluxos_30min_completo.csv', index=False,
                    encoding='utf-8-sig')
erros.to_csv(PASTA_TAB / '27_arquivos_com_erro.csv', index=False,
             encoding='utf-8-sig')

# Quantas meias horas ficaram com flag 0, 1 e 2 em cada teste
flags_resumo = resumo_flags(fluxos_30min)
print('\nFlags de controle de qualidade:')
print(flags_resumo.to_string(index=False))
flags_resumo.to_csv(PASTA_TAB / '28_resumo_flags_qc.csv', index=False,
                    encoding='utf-8-sig')

# Mesma tabela separada por etapa do calculo
PASTA_ETAPAS = PASTA_TAB / 'etapas_30min'
PASTA_ETAPAS.mkdir(exist_ok=True)
for nome, tab in dividir_por_etapa(fluxos_30min, ETAPAS_TABELA_COMPLETA).items():
    tab.to_csv(PASTA_ETAPAS / nome, index=False, encoding='utf-8-sig')
print('\nTabelas salvas em:', PASTA_TAB)


#%% 5.6b Serie temporal dos fluxos de 30 min, pontos coloridos pela flag_geral
# Mesmo formato dos graficos 1 e 2 da etapa 2.2 do EddyPro: horario = FIM do
# intervalo (hora local), noites sombreadas, Tau na convencao do EddyPro
# (rho*cov(u,w), negativo). Grafico 1 com a escala completa; grafico 2 com
# a escala do EddyPro (LIMITES_ZOOM), pontos fora dela como triangulos.

import numpy as np
import matplotlib.pyplot as plt

from config import (LATITUDE, LONGITUDE, FUSO_LOCAL, ROTULOS, NOME_PERIODO,
                    CORES_FLAG, NOMES_FLAG, LIMITES_ZOOM)
from funcoes_eddypro import elevacao_solar, plot_serie_flags

PASTA_FIG = pasta_saida_asc(PERIODO, 'figuras')

t30 = pd.read_csv(PASTA_TAB / '26_fluxos_30min_completo.csv')
inicio_utc = pd.to_datetime(t30['date_utc'] + ' ' + t30['time_start_utc']).dt.tz_localize('UTC')
fim_utc = inicio_utc + pd.Timedelta(minutes=30)
serie_qc = pd.DataFrame({
    'H': t30['H (W/m2)'].values,
    'LE': t30['LE (W/m2)'].values,
    'Tau': t30['Tau_conv_eddypro (N/m2)'].values,
    'flag_geral': t30['flag_geral'].values,
}, index=pd.DatetimeIndex(fim_utc).tz_convert(FUSO_LOCAL))
meio = inicio_utc + pd.Timedelta(minutes=15)
serie_qc['dia'] = (np.asarray(elevacao_solar(meio, LATITUDE, LONGITUDE)) > 0).astype(int)

FLUXOS_QC = {'H': 'flag_geral', 'LE': 'flag_geral', 'Tau': 'flag_geral'}

fig = plot_serie_flags(
    serie_qc, FLUXOS_QC, ROTULOS, CORES_FLAG, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - Raw 10 Hz with QC (no filter)',
    arquivo=PASTA_FIG / '05_serie_temporal_flags_completo.png')
plt.show()

fig = plot_serie_flags(
    serie_qc, FLUXOS_QC, ROTULOS, CORES_FLAG, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - Raw 10 Hz with QC '
           '(no filter, zoomed scale)',
    arquivo=PASTA_FIG / '06_serie_temporal_flags_completo_zoom.png',
    limites=LIMITES_ZOOM)
plt.show()


#%% 5.6c Boxplot por hora do dia, pontos coloridos pela flag_geral e pelo dia
# Mesmo formato dos graficos 3a e 3b da etapa 2.2 do EddyPro. Cada intervalo
# de 30 min entra na hora do seu centro (ex.: 10:00-10:30 -> 10 h). Caixas
# com TODOS os valores (sem filtro); escala do EddyPro (LIMITES_ZOOM).
# Usa a serie_qc montada na 5.6b.

from config import CORES_DIAS
from funcoes_eddypro import plot_boxplot_horario

titulo = (f'Campina - {NOME_PERIODO[PERIODO]} - Raw 10 Hz with QC by hour '
          'of day (no filter)')
fig = plot_boxplot_horario(
    serie_qc, FLUXOS_QC, ROTULOS, CORES_FLAG, NOMES_FLAG, titulo=titulo,
    arquivo=PASTA_FIG / '07a_boxplot_hora_flag_completo.png',
    limites=LIMITES_ZOOM, cor_por='flag')
plt.show()

fig = plot_boxplot_horario(
    serie_qc, FLUXOS_QC, ROTULOS, CORES_FLAG, NOMES_FLAG, titulo=titulo,
    arquivo=PASTA_FIG / '07b_boxplot_hora_dia_completo.png',
    limites=LIMITES_ZOOM, cor_por='dia', cores_dias=CORES_DIAS)
plt.show()


#%% 5.6d Remover as meias horas com flag_geral = 2 e refazer a serie temporal
# Os valores removidos viram NaN (as linhas continuam na tabela) e aparecem
# como falhas na linha. Mesma figura da 5.6b com a escala do EddyPro.

from funcoes_eddypro import remover_por_flag, resumo_fluxos

serie_sem2, removidos = remover_por_flag(serie_qc, FLUXOS_QC, flags_removidas=(2,))
print('Valores removidos (flag 2):')
print(removidos.round(1))

# Estatisticas antes x depois do filtro
unidades = {'H': 'W/m2', 'LE': 'W/m2', 'Tau': 'N/m2'}
colunas_est = ['n_validos', 'min', 'p05', 'p25', 'mediana', 'media',
               'p75', 'p95', 'max']
comparacao = pd.concat(
    {'sem filtro': resumo_fluxos(serie_qc, FLUXOS_QC, unidades)[colunas_est],
     'sem flag 2': resumo_fluxos(serie_sem2, FLUXOS_QC, unidades)[colunas_est]},
    axis=0).swaplevel().sort_index(level=0, sort_remaining=False)
print(comparacao.round(2))
comparacao.round(4).to_csv(PASTA_TAB / '29_estatisticas_sem_flag2_completo.csv',
                           encoding='utf-8-sig')

cores_restantes = {f: c for f, c in CORES_FLAG.items() if f != 2}
fig = plot_serie_flags(
    serie_sem2, FLUXOS_QC, ROTULOS, cores_restantes, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - Raw 10 Hz with QC '
           '(flag 2 removed)',
    arquivo=PASTA_FIG / '08_serie_temporal_sem_flag2_completo.png',
    limites=LIMITES_ZOOM)
plt.show()


#%% 5.6e Serie temporal final (sem flag 2), linhas continuas
# Mesmo formato do grafico final do EddyPro (2.5): H em vermelho, LE em
# amarelo, Tau em azul, sem a cor das flags. Os valores removidos (flag 2)
# ficam como espacos em branco na linha. Usa a serie_sem2 da 5.6d.

from config import CORES_LINHA, LIMITES_FINAL
from funcoes_eddypro import plot_serie_linhas

fig = plot_serie_linhas(
    serie_sem2, FLUXOS_QC, ROTULOS, CORES_LINHA,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - Raw 10 Hz with QC '
           '(flag 2 removed)',
    arquivo=PASTA_FIG / '09_serie_temporal_final_completo.png',
    limites=LIMITES_FINAL, ligar_falhas=False)
plt.show()


#%% 5.7 Ciclo diario (media +/- desvio padrao) sem flag 2
# Usa a serie_sem2 da 5.6d. O ponto de 06/03 22:00-22:30 (H = -937 W m-2,
# flag 1) foi mantido de proposito: nosso controle de qualidade nao tem o
# teste de estacionaridade que o EddyPro usa.

from config import LIMITES_CICLO_CHUVOSO, LIMITES_CICLO_ENERGIA_CHUVOSO
from funcoes_eddypro import (ciclo_diario, plot_ciclo_diario,
                             plot_ciclo_diario_energia, achatar_colunas,
                             salvar_csv)

FLUXOS_LISTA = ['H', 'LE', 'Tau']
ciclo_completo = ciclo_diario(serie_sem2, FLUXOS_LISTA)
print(ciclo_completo[FLUXOS_LISTA].round(2).to_string())

titulo = (f'Campina - {NOME_PERIODO[PERIODO]} - Diurnal Cycle '
          '(mean, raw 10 Hz with QC, flag 2 removed)')
fig = plot_ciclo_diario(
    ciclo_completo, FLUXOS_LISTA, ROTULOS, CORES_LINHA, titulo=titulo,
    arquivo=PASTA_FIG / '10_ciclo_diario_completo.png',
    estatistica='media', faixa='dp', limites=LIMITES_CICLO_CHUVOSO)
plt.show()

fig = plot_ciclo_diario_energia(
    ciclo_completo, CORES_LINHA, titulo=titulo,
    arquivo=PASTA_FIG / '11_ciclo_diario_H_LE_juntos_completo.png',
    estatistica='media', faixa='dp', limites=LIMITES_CICLO_ENERGIA_CHUVOSO)
plt.show()

salvar_csv(achatar_colunas(ciclo_completo),
           PASTA_TAB / '30_ciclo_diario_30min_completo.csv')

#%% 5.7b Comparacao dos ciclos lado a lado (mesma escala):
#      simples (sem QC) x completo (com QC, sem flag 2) x EddyPro (sem flag 2)

from config import (PASTA_SAIDA, LIMITES_COMPARACAO_3PAINEIS,
                    LIMITES_COMPARACAO_ENERGIA)
from funcoes_eddypro import ler_ciclo_csv, plot_comparacao_ciclo

ciclo_simples = ler_ciclo_csv(pasta_saida_asc(PERIODO, 'tabelas', versao='simples')
                              / '06_ciclo_diario_30min_simples.csv')
ciclo_eddypro = ler_ciclo_csv(PASTA_SAIDA / PERIODO / 'tabelas' /
                              '03_ciclo_diario_30min.csv')
ciclos_comp = {'SIMPLES': ciclo_simples, 'COMPLETO': ciclo_completo,
               'EDDYPRO': ciclo_eddypro}
titulos_comp = {'SIMPLES': 'Raw 10 Hz - no QC',
                'COMPLETO': 'Raw 10 Hz - with QC (flag 2 removed)',
                'EDDYPRO': 'EddyPro (flag 2 removed)'}
titulo = (f'Campina - {NOME_PERIODO[PERIODO]} - Diurnal Cycle: '
          'raw 10 Hz (no QC / with QC) x EddyPro (mean)')

fig = plot_comparacao_ciclo(
    ciclos_comp, titulos_comp, CORES_LINHA, ROTULOS, titulo=titulo,
    arquivo=PASTA_FIG / '12_ciclo_diario_simples_completo_eddypro_3paineis.png',
    versao='3paineis', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_3PAINEIS)
plt.show()

fig = plot_comparacao_ciclo(
    ciclos_comp, titulos_comp, CORES_LINHA, ROTULOS, titulo=titulo,
    arquivo=PASTA_FIG / '13_ciclo_diario_simples_completo_eddypro_H_LE_juntos.png',
    versao='energia', estatistica='media', faixa='dp',
    limites=LIMITES_COMPARACAO_ENERGIA)
plt.show()
