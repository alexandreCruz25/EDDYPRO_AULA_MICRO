# -*- coding: utf-8 -*-
"""
Funcoes para a saida de alta frequencia do EddyPro, Level 7 (10 Hz).

Formato do arquivo (eddypro_raw_datasets/level_7/AAAAMMDD-HHMM_raw_dataset_...txt):
  - 1 linha de titulo ('Raw dataset level 7')
  - 8 linhas de legenda (variaveis e unidades)
  - 1 linha com os nomes das colunas
  - 18000 linhas de dados (10 Hz x 30 min), separadas por espacos
O nome marca o FIM do intervalo de 30 min, em UTC (igual ao Full Output).

As colunas ja sao FLUTUACOES (x' = x - media do bloco de 30 min), depois de
picos, crosswind, angulo de ataque, rotacao dupla e time lag. Por isso
aqui NAO se faz rotacao nem se tira a media: so covariancias e fluxos.
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd

from config import FUSO_LOCAL

N_LINHAS_CABECALHO_L7 = 10
COLUNAS_L7 = ['u', 'v', 'w', 'ts', 'co2', 'h2o', 'air_t', 'air_p']
M_AGUA = 18.015e-6          # kg/mmol (18,015 g/mol)

DESCRICAO_COLUNAS_L7 = {
    'u':     ("u'", 'Flutuacao do vento na direcao do vento medio (apos rotacao dupla)', 'm s-1', 'Tau'),
    'v':     ("v'", 'Flutuacao do vento transversal (apos rotacao dupla)', 'm s-1', '-'),
    'w':     ("w'", 'Flutuacao do vento vertical (apos rotacao dupla)', 'm s-1', 'H, LE e Tau'),
    'ts':    ("Ts'", 'Flutuacao da temperatura sonica', 'K', 'H'),
    'co2':   ("CO2'", 'Flutuacao da densidade molar de CO2', 'mmol m-3', '-'),
    'h2o':   ("H2O'", 'Flutuacao da densidade molar de vapor d agua', 'mmol m-3', 'LE'),
    'air_t': ("T_ar'", 'Flutuacao da temperatura do ar', 'K', '-'),
    'air_p': ("p'", 'Flutuacao da pressao do ar', 'Pa', '-'),
}


#%% L7.1 Leitura

def fim_pelo_nome_l7(caminho):
    """'20260304-1430_raw_dataset_...txt' -> Timestamp 2026-03-04 14:30 UTC
    (fim do intervalo)."""
    m = re.match(r'(\d{8})-(\d{4})_', Path(caminho).name)
    return pd.Timestamp(f'{m.group(1)} {m.group(2)}', tz='UTC')


def ler_level7(caminho, ausente=-9999):
    """Le um arquivo do Level 7. -9999 -> NaN (unico tratamento).

    Retorna (df, n_ausentes): df com as 8 colunas em float; n_ausentes =
    numero de -9999 por coluna.
    """
    df = pd.read_csv(caminho, sep=r'\s+', skiprows=N_LINHAS_CABECALHO_L7,
                     header=None, names=COLUNAS_L7, dtype=float)
    ausentes = (df <= ausente + 1e-6)
    return df.mask(ausentes), ausentes.sum()


def tabela_colunas_l7(df, n_ausentes):
    """Tabela das colunas do arquivo: descricao, unidade, uso, -9999 e media
    (a media deve dar ~0, porque ja sao flutuacoes)."""
    linhas = []
    for col in COLUNAS_L7:
        simb, desc, unid, uso = DESCRICAO_COLUNAS_L7[col]
        linhas.append({'coluna': col, 'simbolo': simb, 'descricao': desc,
                       'unidade': unid, 'usada_para': uso,
                       'n_registros': len(df),
                       'n_-9999': int(n_ausentes[col]),
                       'media_(deve_ser_~0)': round(float(df[col].mean()), 6) + 0.0,
                       'desvio_padrao': float(df[col].std())})
    return pd.DataFrame(linhas)


#%% L7.2 e L7.3 Covariancias e fluxos

def covariancia_l7(a, b):
    """Covariancia com divisao por N-1, so nos registros validos nas duas.
    (Tira a media de novo por seguranca; ela ja e ~0.)"""
    m = a.notna() & b.notna()
    x, y = a[m], b[m]
    return float(((x - x.mean()) * (y - y.mean())).sum() / (m.sum() - 1)), int(m.sum())


def fluxos_level7(df, rho, cp, t_ar_k):
    """Fluxos de uma meia hora a partir das flutuacoes do Level 7.

      H   = rho * cp * cov(w', Ts')
      LE  = Lv * M_agua * cov(w', H2O')      (H2O em mmol m-3)
      Tau = sinal(cov(u',w')) * rho * raiz(cov(u',w')^2 + cov(v',w')^2)
            -> mesma definicao do EddyPro (as duas componentes da tensao,
               com o sinal da componente na direcao do vento; negativo)
      Tau_so_uw = rho * cov(u', w')          (so a componente na direcao do
                                              vento, como na folha e no asc)
      u*  = (cov(u',w')^2 + cov(v',w')^2) ^ (1/4)
      Lv  = (2,501 - 0,00237 * T[C]) * 10^6

    rho, cp e T do ar vem do Full Output da mesma meia hora.
    """
    cov_wts, n = covariancia_l7(df['w'], df['ts'])
    cov_wh2o, _ = covariancia_l7(df['w'], df['h2o'])
    cov_uw, _ = covariancia_l7(df['u'], df['w'])
    cov_vw, _ = covariancia_l7(df['v'], df['w'])
    tensao = np.hypot(cov_uw, cov_vw)          # raiz(uw^2 + vw^2)
    lv = (2.501 - 0.00237 * (t_ar_k - 273.15)) * 1e6
    return {
        'cov_w_ts (K m/s)': cov_wts,
        'cov_w_h2o (mmol/m2/s)': cov_wh2o,
        'cov_u_w (m2/s2)': cov_uw,
        'cov_v_w (m2/s2)': cov_vw,
        'rho (kg/m3)': rho,
        'cp (J/kg/K)': cp,
        'Lv (J/kg)': lv,
        'H (W/m2)': rho * cp * cov_wts,
        'LE (W/m2)': lv * M_AGUA * cov_wh2o,
        'Tau (N/m2)': float(np.sign(cov_uw)) * rho * tensao,
        'Tau_so_uw (N/m2)': rho * cov_uw,
        'u_star (m/s)': float(np.sqrt(tensao)),
        'n_registros_validos': n,
    }


def processar_arquivo_level7(caminho, eddypro):
    """Um arquivo do Level 7 -> uma linha da tabela de 30 min.

    eddypro: Full Output lido com ler_full_output (precisa das colunas
    datetime_utc, air_density, air_heat_capacity, air_temperature, H, LE,
    Tau, un_H, un_LE, un_Tau, qc_H, qc_LE, qc_Tau).
    """
    fim_utc = fim_pelo_nome_l7(caminho)
    linha_ep = eddypro.loc[eddypro['datetime_utc'] == fim_utc]
    if linha_ep.empty:
        raise ValueError(f'intervalo {fim_utc} nao encontrado no Full Output')
    ep = linha_ep.iloc[0]

    df, aus = ler_level7(caminho)
    flx = fluxos_level7(df, ep['air_density'], ep['air_heat_capacity'],
                        ep['air_temperature'])
    ini_utc = fim_utc - pd.Timedelta(minutes=30)
    ini_loc, fim_loc = ini_utc.tz_convert(FUSO_LOCAL), fim_utc.tz_convert(FUSO_LOCAL)

    return {
        'arquivo': Path(caminho).name,
        'date_local': f'{ini_loc:%Y-%m-%d}',
        'time_start_local': f'{ini_loc:%H:%M}',
        'time_end_local': f'{fim_loc:%H:%M}',
        'date_utc': f'{ini_utc:%Y-%m-%d}',
        'time_start_utc': f'{ini_utc:%H:%M}',
        'time_end_utc': f'{fim_utc:%H:%M}',
        'n_registros': len(df),
        'n_-9999_max': int(aus.max()),
        **flx,
        'H_eddypro_final (W/m2)': ep['H'],
        'LE_eddypro_final (W/m2)': ep['LE'],
        'Tau_eddypro_final (N/m2)': ep['Tau'],
        'H_eddypro_sem_correcoes_un_H (W/m2)': ep['un_H'],
        'LE_eddypro_sem_correcoes_un_LE (W/m2)': ep['un_LE'],
        'Tau_eddypro_sem_correcoes_un_Tau (N/m2)': ep['un_Tau'],
        'qc_H': ep['qc_H'],
        'qc_LE': ep['qc_LE'],
        'qc_Tau': ep['qc_Tau'],
    }


def processar_pasta_level7(arquivos, eddypro):
    """Laco: um arquivo por vez (le, calcula, guarda uma linha, descarta).
    Erros sao anotados sem interromper. Retorna (tabela, erros)."""
    import time
    linhas, erros = [], []
    t0 = time.perf_counter()
    for i, arq in enumerate(arquivos, start=1):
        try:
            linhas.append(processar_arquivo_level7(arq, eddypro))
        except Exception as erro:                       # noqa: BLE001
            erros.append({'arquivo': Path(arq).name, 'erro': repr(erro)})
        if i % 25 == 0 or i == len(arquivos):
            print(f'  {i}/{len(arquivos)} arquivos '
                  f'({time.perf_counter() - t0:.0f} s)')
    return (pd.DataFrame(linhas),
            pd.DataFrame(erros, columns=['arquivo', 'erro']))


# Tabela de 30 min separada por etapa (mesma ideia das outras versoes)
ETAPAS_TABELA_L7 = {
    'etapa1': ('01_etapa1_leitura_-9999.csv', ['n_registros', 'n_-9999_max',
                                               'n_registros_validos']),
    'etapa2': ('02_etapa2_do_full_output.csv', ['rho (kg/m3)', 'cp (J/kg/K)',
                                                'Lv (J/kg)', 'qc_H', 'qc_LE',
                                                'qc_Tau']),
    'etapa3': ('03_etapa3_covariancias.csv', ['cov_w_ts (K m/s)',
                                              'cov_w_h2o (mmol/m2/s)',
                                              'cov_u_w (m2/s2)',
                                              'cov_v_w (m2/s2)']),
    'etapa4': ('04_etapa4_fluxos.csv', ['H (W/m2)', 'LE (W/m2)', 'Tau (N/m2)',
                                        'Tau_so_uw (N/m2)', 'u_star (m/s)']),
    'etapa5': ('05_etapa5_comparacao_eddypro.csv',
               ['H (W/m2)', 'H_eddypro_sem_correcoes_un_H (W/m2)',
                'H_eddypro_final (W/m2)', 'LE (W/m2)',
                'LE_eddypro_sem_correcoes_un_LE (W/m2)',
                'LE_eddypro_final (W/m2)', 'Tau (N/m2)',
                'Tau_so_uw (N/m2)',
                'Tau_eddypro_sem_correcoes_un_Tau (N/m2)',
                'Tau_eddypro_final (N/m2)']),
}


#%% L7.7 Estatisticas da comparacao meia hora a meia hora

def estatisticas_pareadas(x, y):
    """n, r, inclinacao e intercepto (x = nosso, y = referencia; reta x = a*y + b),
    vies medio (x - y) e RMSE, so nos pares validos."""
    m = x.notna() & y.notna()
    x, y = x[m].astype(float), y[m].astype(float)
    if len(x) < 3:
        return {'n': len(x)}
    a, b = np.polyfit(y, x, 1)
    return {'n': len(x), 'r': float(np.corrcoef(x, y)[0, 1]),
            'inclinacao': float(a), 'intercepto': float(b),
            'vies_medio': float((x - y).mean()),
            'rmse': float(np.sqrt(((x - y) ** 2).mean()))}
