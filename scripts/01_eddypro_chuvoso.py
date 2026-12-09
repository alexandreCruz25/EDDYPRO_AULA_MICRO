# -*- coding: utf-8 -*-
"""
Etapa 2 - Dados processados pelo EddyPro: periodo CHUVOSO (04 a 09/03/2026)

Subetapas
  2.1 Leitura e conferencia do full_output      <- feita
  2.2 Inspecao das series (sem filtro)           <- graficos 1, 2 e 3 (3a e 3b) feitos
  2.3 Controle de qualidade                      <- remocao da flag 2 feita
  2.4 Serie temporal apos o controle de qualidade <- feita
  2.5 Serie temporal final (linhas continuas)    <- feita
  2.6 Ciclo diario (30 min, media; 3 paineis e H+LE juntos) <- feito
  2.7 Salvar tabelas                            <- feita

Rode celula por celula (#%%) no Spyder ou no VS Code.
"""

#%% 0. Bibliotecas e configuracoes

import sys
from pathlib import Path

import pandas as pd

# permite importar config.py e funcoes_eddypro.py da pasta scripts/
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
except NameError:
    sys.path.insert(0, str(Path.cwd()))

from config import FULL_OUTPUT, FLUXOS
from funcoes_eddypro import (ler_full_output, checar_intervalos,
                             resumo_fluxos, contar_flags)

PERIODO = 'CHUVOSO'

pd.set_option('display.width', 140)
pd.set_option('display.max_columns', 20)

#%% 2.1 Leitura do full_output

arquivo = FULL_OUTPUT[PERIODO]
print('Lendo:', arquivo.name)

df, unidades = ler_full_output(arquivo)

print('Dimensoes (linhas, colunas):', df.shape)
print('Inicio (local):', df.index[0])
print('Fim    (local):', df.index[-1])

#%% 2.1 Conferir colunas de interesse e unidades

colunas = ['datetime_utc', 'filename'] + [c for par in FLUXOS.items() for c in par]
print(df[colunas].head())
print()
print('Unidades:')
print(unidades[list(FLUXOS)])

#%% 2.1 Conferir regularidade da serie (30 em 30 min)

info = checar_intervalos(df)
print('Registros:', info['n_registros'], '| esperados:', info['n_esperado'],
      '| faltando:', info['faltando'], '| duplicados:', info['duplicados'])
if len(info['lacunas']):
    print('Lacunas encontradas:')
    print(info['lacunas'])
else:
    print('Sem lacunas: serie completa de 30 em 30 min.')

#%% 2.1 Dia/noite: conferencia da coluna 'daytime' do EddyPro
# 'dia' e calculado no script pela elevacao do sol. Se o EddyPro estivesse
# com o fuso certo, as duas colunas concordariam quase sempre.

concorda = (df['dia'] == df['daytime']).mean() * 100
print(f"'daytime' do EddyPro concorda com o sol em {concorda:.0f}% dos registros")
# primeiro e ultimo intervalo diurno de cada dia, pelos dois criterios
# (horario = fim do intervalo de 30 min, hora local)
dias_cmp = pd.DataFrame({
    'dia (sol)': df.index[df['dia'] == 1].to_series().groupby(
        df.index[df['dia'] == 1].date).agg(['first', 'last'])
        .apply(lambda r: f"{r['first']:%H:%M} - {r['last']:%H:%M}", axis=1),
    'daytime (EddyPro)': df.index[df['daytime'] == 1].to_series().groupby(
        df.index[df['daytime'] == 1].date).agg(['first', 'last'])
        .apply(lambda r: f"{r['first']:%H:%M} - {r['last']:%H:%M}", axis=1),
})
print(dias_cmp)

#%% 2.1 Resumo dos fluxos (ainda SEM nenhum filtro)

print(resumo_fluxos(df, FLUXOS, unidades).round(2))

#%% 2.1 Flags de qualidade (0 = melhor, 1 = intermediaria, 2 = ruim)

print(contar_flags(df, FLUXOS))

#%% 2.2 Grafico 1 - Serie temporal sem filtro, colorida pela flag de qualidade

import matplotlib.pyplot as plt

from config import ROTULOS, NOME_PERIODO, CORES_FLAG, NOMES_FLAG, pasta_saida
from funcoes_eddypro import plot_serie_flags

fig = plot_serie_flags(
    df, FLUXOS, ROTULOS, CORES_FLAG, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - EddyPro fluxes (no filter)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '01_serie_temporal_flags.png')
plt.show()

#%% 2.2 Grafico 2 - Mesma serie com a escala limitada (zoom)
# Os pontos fora da faixa de LIMITES_ZOOM (config.py) aparecem como
# triangulos na borda, com o valor real escrito ao lado.

from config import LIMITES_ZOOM

fig = plot_serie_flags(
    df, FLUXOS, ROTULOS, CORES_FLAG, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - EddyPro fluxes '
           '(no filter, zoomed scale)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '02_serie_temporal_zoom.png',
    limites=LIMITES_ZOOM)
plt.show()

#%% 2.2 Grafico 3a - Boxplot por hora do dia, pontos coloridos pela flag
# Cada intervalo de 30 min entra na hora do seu centro (ex.: 10:00-10:30 -> 10 h).
# Caixas com TODOS os valores (sem filtro); mesma escala do grafico 2.

from config import CORES_DIAS
from funcoes_eddypro import plot_boxplot_horario

fig = plot_boxplot_horario(
    df, FLUXOS, ROTULOS, CORES_FLAG, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - EddyPro fluxes by hour '
           'of day (no filter)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '03a_boxplot_hora_flag.png',
    limites=LIMITES_ZOOM, cor_por='flag')
plt.show()

#%% 2.2 Grafico 3b - Mesmo boxplot, pontos coloridos pelo dia

fig = plot_boxplot_horario(
    df, FLUXOS, ROTULOS, CORES_FLAG, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - EddyPro fluxes by hour '
           'of day (no filter)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '03b_boxplot_hora_dia.png',
    limites=LIMITES_ZOOM, cor_por='dia', cores_dias=CORES_DIAS)
plt.show()

#%% 2.3 Controle de qualidade - remover os valores com flag 2
# Cada fluxo e filtrado pela sua propria flag (qc_H, qc_LE, qc_Tau).
# Os valores removidos viram NaN; as linhas continuam na tabela.

from funcoes_eddypro import remover_por_flag

df_qc, removidos = remover_por_flag(df, FLUXOS, flags_removidas=(2,))
print('Valores removidos (flag 2):')
print(removidos.round(1))

#%% 2.3 Estatisticas antes x depois do filtro

antes = resumo_fluxos(df, FLUXOS, unidades)
depois = resumo_fluxos(df_qc, FLUXOS, unidades)

colunas_est = ['n_validos', 'min', 'p05', 'p25', 'mediana', 'media',
               'p75', 'p95', 'max']
comparacao = pd.concat({'sem filtro': antes[colunas_est],
                        'sem flag 2': depois[colunas_est]}, axis=0)
comparacao = comparacao.swaplevel().sort_index(level=0, sort_remaining=False)
print(comparacao.round(2))

#%% 2.3 Valores extremos que AINDA restam (flag 0 ou 1 fora de LIMITES_ZOOM)

for var in FLUXOS:
    ymin, ymax = LIMITES_ZOOM[var]
    s = df_qc[var]
    fora = df_qc.loc[(s < ymin) | (s > ymax), [var, FLUXOS[var]]]
    print(f'\n{var}: {len(fora)} valor(es) fora de {LIMITES_ZOOM[var]}')
    if len(fora):
        print(fora)

#%% 2.4 Serie temporal apos remover a flag 2
# Mesma figura do grafico 2 (escala limitada), agora com df_qc.
# Os valores removidos aparecem como falhas na linha. O registro de
# 08/03 08:00 (flag 1) foi mantido de proposito e aparece fora da escala.

cores_restantes = {f: c for f, c in CORES_FLAG.items() if f != 2}

fig = plot_serie_flags(
    df_qc, FLUXOS, ROTULOS, cores_restantes, NOMES_FLAG,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - EddyPro fluxes '
           '(flag 2 removed)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '04_serie_temporal_sem_flag2.png',
    limites=LIMITES_ZOOM)
plt.show()

#%% 2.5 Grafico final da serie temporal (sem flag 2), linhas continuas
# H em vermelho, LE em amarelo, Tau em azul; estilo das figuras dos brutos.
# Os valores removidos (flag 2) ficam como espacos em branco na linha:
# mostram onde e quanto dado saiu no controle de qualidade.

from config import CORES_LINHA, LIMITES_FINAL
from funcoes_eddypro import plot_serie_linhas

fig = plot_serie_linhas(
    df_qc, FLUXOS, ROTULOS, CORES_LINHA,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - EddyPro Fluxes (flag 2 removed)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '05_serie_temporal_final.png',
    limites=LIMITES_FINAL, ligar_falhas=False)
plt.show()

#%% 2.6 Ciclo diario - tabela (mediana, p25, p75, media, dp e n a cada 30 min)
# Dados sem flag 2 (df_qc). Cada registro entra no horario de INICIO do
# seu intervalo: o registro das 10:30 (10:00-10:30) vai para 10:00.

from funcoes_eddypro import ciclo_diario, plot_ciclo_diario

ciclo = ciclo_diario(df_qc, FLUXOS)
print(ciclo[['H', 'LE', 'Tau']].round(2).to_string())

#%% 2.6 Ciclo diario - grafico (MEDIA + faixa de +/- 1 desvio padrao)
# A media foi escolhida para deixar visiveis os valores que destoam
# (ex.: o registro de 08/03 08:00, mantido de proposito). Para voltar a
# mediana: estatistica='mediana', faixa=('p25', 'p75').
# H e Tau com escala limitada (LIMITES_CICLO_CHUVOSO, no config.py) e o
# horario da falha destacado (DESTAQUE_CHUVOSO).

from config import LIMITES_CICLO_CHUVOSO, DESTAQUE_CHUVOSO

fig = plot_ciclo_diario(
    ciclo, FLUXOS, ROTULOS, CORES_LINHA,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - Diurnal Cycle (mean, EddyPro, flag 2 removed)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '06_ciclo_diario.png',
    estatistica='media', faixa='dp',
    limites=LIMITES_CICLO_CHUVOSO, destaque=DESTAQUE_CHUVOSO)
plt.show()

#%% 2.6 Ciclo diario - H e LE no mesmo painel (mesma escala) + Tau embaixo
# MEDIA + faixa de +/- 1 desvio padrao, com escala limitada e o horario da
# falha destacado, como no grafico de 3 paineis.

from config import LIMITES_CICLO_ENERGIA_CHUVOSO
from funcoes_eddypro import plot_ciclo_diario_energia

fig = plot_ciclo_diario_energia(
    ciclo, CORES_LINHA,
    titulo=f'Campina - {NOME_PERIODO[PERIODO]} - Diurnal Cycle (mean, EddyPro, flag 2 removed)',
    arquivo=pasta_saida(PERIODO, 'figuras') / '07_ciclo_diario_H_LE_juntos.png',
    estatistica='media', faixa='dp',
    limites=LIMITES_CICLO_ENERGIA_CHUVOSO, destaque=DESTAQUE_CHUVOSO)
plt.show()

#%% 2.7 Salvar as tabelas em CSV
# As figuras ja sao salvas nas celulas de cada grafico.

from funcoes_eddypro import achatar_colunas, salvar_csv

pasta_tab = pasta_saida(PERIODO, 'tabelas')

# Estatisticas de cada fluxo antes e depois de remover a flag 2
salvar_csv(comparacao.rename_axis(['variavel', 'filtro']),
           pasta_tab / '01_estatisticas_antes_depois.csv')

# Quantos valores sairam com a flag 2
salvar_csv(removidos, pasta_tab / '02_valores_removidos_flag2.csv', casas=1)

# Ciclo diario a cada 30 min (mediana, p25, p75, media e n)
salvar_csv(achatar_colunas(ciclo), pasta_tab / '03_ciclo_diario_30min.csv')

# Serie de 30 min ja filtrada (sem flag 2), para a comparacao com o SECO
colunas_serie = ['datetime_utc', 'dia'] + [c for par in FLUXOS.items() for c in par]
serie = df_qc[colunas_serie].copy()
serie.index = serie.index.tz_localize(None)
serie.index.name = 'datetime_local_fim_intervalo'
serie['datetime_utc'] = serie['datetime_utc'].dt.tz_localize(None)
salvar_csv(serie, pasta_tab / '04_serie_30min_sem_flag2.csv')
