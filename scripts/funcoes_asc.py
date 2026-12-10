# -*- coding: utf-8 -*-
"""
Funcoes para os dados brutos de 10 Hz (.asc do LI-7500DS + anemometro sonico).

Formato do .asc (extraido do .ghg):
  - 7 linhas de cabecalho do instrumento (Model, SN, ..., Timezone: UTC)
  - 1 linha 'DATAH' com os nomes das colunas
  - linhas 'DATA' com os registros (10 por segundo), separadas por tabulacao
O nome do arquivo marca o INICIO do intervalo de 30 min, em UTC.
"""

import re
from pathlib import Path

import pandas as pd

from config import FUSO_ORIGEM, FUSO_LOCAL

N_LINHAS_CABECALHO = 7


#%% Leitura

def ler_cabecalho_asc(caminho):
    """Le as 7 linhas de cabecalho do instrumento e devolve um dicionario
    (ex.: {'Model': 'LI-7500DS ...', 'Timezone': 'UTC', ...})."""
    cabecalho = {}
    with open(caminho, 'r', errors='replace') as f:
        for _ in range(N_LINHAS_CABECALHO):
            linha = f.readline().rstrip('\n')
            chave, _, valor = linha.partition(':')
            cabecalho[chave.strip()] = valor.strip()
    return cabecalho


def ler_asc(caminho):
    """Le um arquivo .asc inteiro (todas as colunas).

    Mantem as colunas originais, inclusive 'Date' e 'Time' (texto, UTC), e
    acrescenta duas colunas de horario calculadas de Seconds + Nanoseconds:
      datetime_utc   - instante de cada registro em UTC
      datetime_local - o mesmo instante em hora de Manaus (UTC-4)
    A primeira coluna ('DATAH'/'DATA'), que so marca o tipo da linha, e
    descartada.

    Retorna (df, cabecalho).
    """
    cabecalho = ler_cabecalho_asc(caminho)
    df = pd.read_csv(caminho, sep='\t', skiprows=N_LINHAS_CABECALHO,
                     dtype={'Date': str, 'Time': str})
    df = df.drop(columns='DATAH')

    tempo = pd.to_datetime(df['Seconds'] * 1_000_000_000 + df['Nanoseconds'],
                           unit='ns', utc=True)
    if FUSO_ORIGEM != 'UTC':
        raise ValueError('ler_asc supoe arquivos em UTC')
    df['datetime_utc'] = tempo
    df['datetime_local'] = tempo.dt.tz_convert(FUSO_LOCAL)
    return df, cabecalho


# Grupo, descricao e uso de cada coluna do .asc (para a tabela da 5.1a)
DESCRICAO_COLUNAS = {
    'Seconds': ('Tempo', 'Segundos desde 01/01/1970 00:00 UTC', 'Tempo'),
    'Nanoseconds': ('Tempo', 'Fracao do segundo, em nanossegundos (100000000 = 0,1 s)', 'Tempo'),
    'Sequence Number': ('Tempo', 'Contador de registros do SmartFlux (serve para achar registros perdidos)', 'Controle de qualidade'),
    'Diagnostic Value': ('Diagnostico', 'Codigo de diagnostico do LI-7500DS, em bits (decodificar na 5.1c)', 'Controle de qualidade'),
    'Diagnostic Value 2': ('Diagnostico', 'Segundo codigo de diagnostico do LI-7500DS', 'Controle de qualidade'),
    'DS Diagnostic Value': ('Diagnostico', 'Diagnostico especifico do modelo DS', 'Controle de qualidade'),
    'Date': ('Tempo', 'Data do registro (UTC), em texto', 'Tempo (guia de leitura)'),
    'Time': ('Tempo', 'Hora do registro (UTC) no formato hh:mm:ss:ms, em texto', 'Tempo (guia de leitura)'),
    'CO2 Absorptance': ('Gases (IRGA)', 'Absorbancia de CO2 medida pelo analisador', '-'),
    'H2O Absorptance': ('Gases (IRGA)', 'Absorbancia de H2O medida pelo analisador', '-'),
    'CO2 (mmol/m^3)': ('Gases (IRGA)', 'Densidade molar de CO2', '-'),
    'CO2 (mg/m^3)': ('Gases (IRGA)', 'Densidade massica de CO2', '-'),
    'H2O (mmol/m^3)': ('Gases (IRGA)', 'Densidade molar de vapor d agua', '-'),
    'H2O (g/m^3)': ('Gases (IRGA)', 'Densidade massica de vapor d agua (umidade absoluta)', '-'),
    'Temperature (C)': ('Ambiente no IRGA', 'Temperatura do ar no IRGA (termistor, resposta lenta)', '-'),
    'Pressure (kPa)': ('Ambiente no IRGA', 'Pressao atmosferica medida no IRGA', 'Fluxos (p em theta, q e rho)'),
    'Cooler Voltage (V)': ('Internas do IRGA', 'Tensao do resfriador do detector', '-'),
    'Chopper Cooler Voltage (V)': ('Internas do IRGA', 'Tensao do resfriador do chopper', '-'),
    'Vin SmartFlux (V)': ('Internas do IRGA', 'Tensao de alimentacao do SmartFlux', '-'),
    'CO2 (umol/mol)': ('Gases (IRGA)', 'Fracao molar de CO2', '-'),
    'H2O (mmol/mol)': ('Gases (IRGA)', 'Fracao molar de vapor d agua', 'Fluxos (e e q -> LE)'),
    'Dew Point (C)': ('Gases (IRGA)', 'Temperatura do ponto de orvalho', '-'),
    'CO2 Signal Strength': ('Diagnostico', 'Intensidade do sinal do IRGA (%); cai com janela suja ou chuva', 'Controle de qualidade'),
    'H2O Sample': ('Internas do IRGA', 'Sinal bruto do detector de H2O (amostra)', '-'),
    'H2O Reference': ('Internas do IRGA', 'Sinal bruto do detector de H2O (referencia)', '-'),
    'CO2 Sample': ('Internas do IRGA', 'Sinal bruto do detector de CO2 (amostra)', '-'),
    'CO2 Reference': ('Internas do IRGA', 'Sinal bruto do detector de CO2 (referencia)', '-'),
    'Vin DSI (V)': ('Internas do IRGA', 'Tensao de entrada da unidade de interface (DSI)', '-'),
    'U (m/s)': ('Sonico', 'Componente do vento no eixo x do anemometro', 'Fluxos (u -> tau)'),
    'V (m/s)': ('Sonico', 'Componente do vento no eixo y do anemometro', 'Fluxos (rotacao)'),
    'W (m/s)': ('Sonico', 'Componente vertical do vento (eixo z)', 'Fluxos (w -> H, LE e tau)'),
    'T (C)': ('Sonico', 'Temperatura sonica (10 Hz)', 'Fluxos (theta -> H)'),
    'Anemometer Diagnostics': ('Diagnostico', 'Diagnostico do anemometro sonico (0 = sem erro)', 'Controle de qualidade'),
    'CHK': ('Tempo', 'Checksum da linha (controle de transmissao dos dados)', '-'),
    'datetime_utc': ('Criada no Python', 'Data e hora UTC de cada registro (Seconds + Nanoseconds)', 'Tempo'),
    'datetime_local': ('Criada no Python', 'Data e hora local de Manaus (UTC-4)', 'Tempo'),
}


def tabela_colunas(df):
    """Lista das colunas com unidade (tirada do parentese do nome), grupo,
    descricao, uso na atividade, tipo, numero de valores vazios e o
    primeiro valor."""
    linhas = []
    for i, col in enumerate(df.columns, start=1):
        m = re.search(r'\(([^)]*)\)\s*$', col)
        grupo, descricao, uso = DESCRICAO_COLUNAS.get(col, ('', '', ''))
        linhas.append({
            'n': i,
            'coluna': col,
            'unidade': m.group(1) if m else '',
            'grupo': grupo,
            'descricao': descricao,
            'uso_na_atividade': uso,
            'tipo': str(df[col].dtype),
            'vazios': int(df[col].isna().sum()),
            'primeiro_valor': df[col].iloc[0],
        })
    return pd.DataFrame(linhas).set_index('n')


#%% Regularidade e horario (5.1b)

def inicio_pelo_nome(caminho):
    """Horario de inicio (UTC) escrito no nome do arquivo,
    ex.: 2026-03-04T140000_smart3-00278.asc -> 2026-03-04 14:00:00 UTC."""
    from pathlib import Path
    return pd.to_datetime(Path(caminho).name[:17], format='%Y-%m-%dT%H%M%S',
                          utc=True)


def checar_regularidade(df, caminho, freq_hz=10, duracao_min=30):
    """Confere se o arquivo e regular no tempo.

    Retorna (resumo, contagens, irregulares):
      resumo    - tabela item / valor / esperado / ok
      contagens - quantas vezes aparece cada passo de tempo (s) e cada
                  passo do Sequence Number
      irregulares - as linhas em que o passo de tempo nao foi 0,1 s
    """
    esperado_n = freq_hz * 60 * duracao_min
    passo_esperado = 1 / freq_hz

    tempo = df['datetime_utc']
    passo_t = tempo.diff().dt.total_seconds().round(6).iloc[1:]
    passo_seq = df['Sequence Number'].diff().iloc[1:].astype(int)
    passo_seq_tipico = int(passo_seq.mode().iloc[0])

    # horario do texto Date + Time ('14:00:00:100' -> '14:00:00.100')
    texto = df['Date'] + ' ' + df['Time'].str.replace(
        r':(\d{3})$', r'.\1', regex=True)
    tempo_texto = pd.to_datetime(texto, format='%Y-%m-%d %H:%M:%S.%f',
                                 utc=True)
    # o texto so tem milissegundos; diferencas < 1 ms sao arredondamento
    dif_texto = (tempo_texto - tempo).dt.total_seconds().abs()
    n_diferente = int((dif_texto >= 0.001).sum())

    inicio_nome = inicio_pelo_nome(caminho)
    fim_esperado = (inicio_nome + pd.Timedelta(minutes=duracao_min)
                    - pd.Timedelta(seconds=passo_esperado))

    itens = [
        ('Numero de registros', len(df), esperado_n,
         len(df) == esperado_n),
        ('Registros com horario repetido', int(tempo.duplicated().sum()), 0,
         not tempo.duplicated().any()),
        ('Passo de tempo minimo (s)', passo_t.min(), passo_esperado,
         passo_t.min() == passo_esperado),
        ('Passo de tempo maximo (s)', passo_t.max(), passo_esperado,
         passo_t.max() == passo_esperado),
        ('Passos de tempo diferentes de 0,1 s', int((passo_t != passo_esperado).sum()), 0,
         bool((passo_t == passo_esperado).all())),
        ('Passo tipico do Sequence Number', passo_seq_tipico, '(constante)', True),
        ('Saltos no Sequence Number (passo diferente do tipico)',
         int((passo_seq != passo_seq_tipico).sum()), 0,
         bool((passo_seq == passo_seq_tipico).all())),
        ('Linhas em que Date+Time difere do horario calculado (>= 1 ms)',
         n_diferente, 0, n_diferente == 0),
        ('Maior diferenca entre Date+Time e o horario calculado (s)',
         round(dif_texto.max(), 6), '< 0.001', dif_texto.max() < 0.001),
        ('Inicio pelo nome do arquivo (UTC)', str(inicio_nome), '-', True),
        ('Inicio do arquivo (UTC)', str(tempo.iloc[0]), str(inicio_nome),
         tempo.iloc[0] == inicio_nome),
        ('Fim do arquivo (UTC)', str(tempo.iloc[-1]), str(fim_esperado),
         tempo.iloc[-1] == fim_esperado),
        ('Inicio do arquivo (local)', str(df['datetime_local'].iloc[0]), '-', True),
        ('Fim do arquivo (local)', str(df['datetime_local'].iloc[-1]), '-', True),
    ]
    resumo = pd.DataFrame(itens, columns=['item', 'valor', 'esperado', 'ok'])
    resumo['ok'] = resumo['ok'].map({True: 'sim', False: 'NAO'})

    contagens = pd.concat([
        passo_t.value_counts().rename_axis('passo').reset_index()
               .assign(variavel='Passo de tempo (s)'),
        passo_seq.value_counts().rename_axis('passo').reset_index()
                 .assign(variavel='Passo do Sequence Number'),
    ], ignore_index=True)[['variavel', 'passo', 'count']]
    contagens = contagens.rename(columns={'count': 'n_vezes'})

    linhas = passo_t.index[passo_t != passo_esperado]
    irregulares = df.loc[linhas, ['Sequence Number', 'Seconds', 'Nanoseconds',
                                  'Date', 'Time']].copy()
    irregulares.insert(0, 'linha', linhas)
    irregulares['passo_tempo_s'] = passo_t.loc[linhas]
    irregulares['passo_sequence'] = passo_seq.loc[linhas]
    return resumo, contagens, irregulares


#%% Diagnosticos (5.1c)

# LI-7500DS, coluna 'Diagnostic Value' (manual LI-COR, "Gas analyzer
# diagnostics"): bits 0-3 = intensidade do sinal (valor x 6,67 = %);
# bits 4-7 = 1 quando OK.
BITS_DIAG_7500 = {4: 'Sync', 5: 'PLL', 6: 'Detector', 7: 'Chopper'}

# LI-7500DS, coluna 'DS Diagnostic Value': cada bit = 1 indica problema.
# (bits 0, 1, 2, 5 e 6 sao 'no operation', sempre 0)
BITS_DS_DIAG = {
    3: ('DIRT', 'Sinal de CO2 < 80 (janela suja)'),
    4: ('PRESSURESENSOR', 'Falha no sensor de pressao'),
    7: ('CALIBRATING', 'Em calibracao'),
    8: ('DETECTORTEMP', 'Temperatura do detector fora da faixa'),
    9: ('CHOPPERTEMP', 'Temperatura do chopper fora da faixa'),
    10: ('DETECTORTECLIMIT', 'Limite do resfriador do detector'),
    11: ('CHOPPERTECLIMIT', 'Limite do resfriador do chopper'),
    12: ('CHOPPERUNLOCKED', 'Motor do chopper parado ou fora de controle'),
    13: ('TECDRVFAILED', 'Driver do resfriador desarmou'),
    14: ('NOSIGNAL', 'Sinal de CO2 < 50'),
    15: ('NOTREADY', 'Nao pronto (aquecimento)'),
}


def decodificar_diag_7500(valor):
    """Separa o 'Diagnostic Value' em sinal (%) e nos 4 bits de estado."""
    valor = int(valor)
    linha = {'Diagnostic Value': valor,
             'binario': format(valor, '08b'),
             'sinal_pelos_bits_0a3_%': round((valor & 0b1111) * 6.67, 1)}
    for bit, nome in BITS_DIAG_7500.items():
        linha[nome] = 'OK' if (valor >> bit) & 1 else 'PROBLEMA'
    return linha


def analisar_diagnosticos(df):
    """Resumo dos diagnosticos de um arquivo.

    Retorna (resumo, diag_7500, ds_bits, contagens):
      resumo     - tabela item / valor
      diag_7500  - cada valor distinto de 'Diagnostic Value', decodificado
      ds_bits    - registros com cada bit de 'DS Diagnostic Value' = 1
      contagens  - valores distintos de 'Diagnostic Value 2' e
                   'Anemometer Diagnostics'
    """
    n = len(df)

    # Diagnostic Value (LI-7500DS)
    cont = df['Diagnostic Value'].value_counts().sort_index()
    diag_7500 = pd.DataFrame([decodificar_diag_7500(v) for v in cont.index])
    diag_7500['n_registros'] = cont.values
    estado_ok = (df['Diagnostic Value'] & 0b11110000) == 0b11110000

    # DS Diagnostic Value: quantos registros com cada bit ligado
    ds = df['DS Diagnostic Value'].astype(int)
    ds_bits = pd.DataFrame([
        {'bit': b, 'nome': nome, 'significado_quando_1': desc,
         'n_registros_com_bit_1': int(((ds // 2**b) % 2).sum())}
        for b, (nome, desc) in BITS_DS_DIAG.items()])

    # Outros diagnosticos
    contagens = pd.concat([
        df[col].value_counts().sort_index().rename_axis('valor')
          .reset_index(name='n_registros').assign(coluna=col)
        for col in ['Diagnostic Value 2', 'Anemometer Diagnostics']
    ], ignore_index=True)[['coluna', 'valor', 'n_registros']]

    # Intensidade do sinal do IRGA
    sinal = df['CO2 Signal Strength']
    resumo = pd.DataFrame([
        ('Registros no arquivo', n),
        ('Diagnostic Value: registros com Sync, PLL, Detector e Chopper OK',
         int(estado_ok.sum())),
        ('Diagnostic Value: registros com algum desses bits em problema',
         int((~estado_ok).sum())),
        ('DS Diagnostic Value: registros diferentes de 0', int((ds != 0).sum())),
        ('Anemometer Diagnostics: registros diferentes de 0 (0 = OK)',
         int((df['Anemometer Diagnostics'] != 0).sum())),
        ('CO2 Signal Strength minimo (%)', round(sinal.min(), 2)),
        ('CO2 Signal Strength percentil 5 (%)', round(sinal.quantile(0.05), 2)),
        ('CO2 Signal Strength mediana (%)', round(sinal.median(), 2)),
        ('CO2 Signal Strength media (%)', round(sinal.mean(), 2)),
        ('CO2 Signal Strength maximo (%)', round(sinal.max(), 2)),
        ('CO2 Signal Strength: registros < 80 (janela suja, LI-COR)',
         int((sinal < 80).sum())),
        ('CO2 Signal Strength: registros < 50 (sem sinal, LI-COR)',
         int((sinal < 50).sum())),
    ], columns=['item', 'valor'], dtype=object)

    # Valores -9999 (codigo de dado ausente) em cada coluna numerica
    numericas = df.select_dtypes('number').columns
    ausentes = (df[numericas] == -9999).sum()
    ausentes = ausentes[ausentes > 0]
    extra = pd.DataFrame(
        [(f'Registros com -9999 (dado ausente) em {c}', int(v))
         for c, v in ausentes.items()] or
        [('Registros com -9999 (dado ausente) em alguma coluna', 0)],
        columns=['item', 'valor'], dtype=object)
    resumo = pd.concat([resumo, extra], ignore_index=True)
    resumo['valor'] = resumo['valor'].astype(object)
    return resumo, diag_7500, ds_bits, contagens


#%% Estatisticas basicas (5.1d)

# Variaveis que entram no calculo dos fluxos
VARIAVEIS_FLUXO = ['U (m/s)', 'V (m/s)', 'W (m/s)', 'T (C)',
                   'H2O (mmol/mol)', 'Pressure (kPa)']


def estatisticas_basicas(df, colunas=VARIAVEIS_FLUXO, ausente=-9999):
    """Minimo, media, maximo e desvio padrao de cada coluna.

    Os valores iguais a `ausente` (-9999) sao IGNORADOS so neste calculo;
    o DataFrame original nao e alterado.
    """
    linhas = []
    for col in colunas:
        x = df[col]
        n_ausente = int((x == ausente).sum())
        x = x[x != ausente]
        linhas.append({
            'variavel': col,
            'grupo': DESCRICAO_COLUNAS.get(col, ('',))[0],
            'n_validos': int(x.notna().sum()),
            'n_ausentes_-9999': n_ausente,
            'minimo': x.min(),
            'media': x.mean(),
            'maximo': x.max(),
            'desvio_padrao': x.std(),
        })
    return pd.DataFrame(linhas)


def colunas_numericas(df):
    """Todas as colunas numericas do .asc (exclui Date, Time e as colunas
    de datetime criadas no Python)."""
    return list(df.select_dtypes('number').columns)


#%% Grafico das series de 10 Hz (5.1e)

# Rotulos (em ingles) e cores das series de 10 Hz
ROTULOS_10HZ = {
    'U (m/s)': 'u (m s$^{-1}$)',
    'V (m/s)': 'v (m s$^{-1}$)',
    'W (m/s)': 'w (m s$^{-1}$)',
    'T (C)': 'Sonic T (°C)',
    'H2O (mmol/mol)': 'H$_2$O (mmol mol$^{-1}$)',
}
CORES_10HZ = {
    'U (m/s)': '#0072B2',
    'V (m/s)': '#56B4E9',
    'W (m/s)': '#009E73',
    'T (C)': '#D55E00',
    'H2O (mmol/mol)': '#CC79A7',
}


def plot_series_10hz(df, titulo, arquivo=None, colunas=None, rotulos=None,
                     cores=None, ausente=-9999):
    """Series de 10 Hz de um arquivo, uma variavel por painel, no horario
    local. Os valores -9999 ficam de fora (aparecem como falha na linha).
    A linha tracejada cinza e a media dos 30 min (ignorando os -9999)."""
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates

    colunas = colunas or list(ROTULOS_10HZ)
    rotulos = rotulos or ROTULOS_10HZ
    cores = cores or CORES_10HZ
    tempo = df['datetime_local']

    fig, eixos = plt.subplots(len(colunas), 1, figsize=(10, 1.9 * len(colunas)),
                              sharex=True)
    for ax, col in zip(eixos, colunas):
        y = df[col].where(df[col] != ausente)
        ax.plot(tempo, y, color=cores.get(col, 'k'), lw=0.4)
        ax.axhline(y.mean(), color='0.35', lw=1, ls='--')
        ax.set_ylabel(rotulos.get(col, col))
        ax.grid(alpha=0.3)
        ax.margins(x=0)

    fmt = mdates.DateFormatter('%H:%M', tz=tempo.dt.tz)
    eixos[-1].xaxis.set_major_formatter(fmt)
    eixos[-1].xaxis.set_major_locator(mdates.MinuteLocator(byminute=range(0, 60, 5),
                                                           tz=tempo.dt.tz))
    eixos[-1].set_xlabel('Local time (UTC-4)')
    eixos[0].set_title(titulo, loc='left')
    eixos[0].plot([], [], color='0.35', lw=1, ls='--', label='30-min mean')
    eixos[0].legend(loc='upper right', frameon=False)
    fig.align_ylabels(eixos)
    fig.tight_layout()
    if arquivo is not None:
        fig.savefig(arquivo, dpi=200, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


#%% Controle de qualidade - 5.2a Dado ausente (-9999)

def _blocos_de_falha(mascara):
    """Para uma serie booleana (True = falha), devolve uma lista de
    (posicao_inicio, posicao_fim, n_registros) de cada bloco seguido."""
    import numpy as np
    m = np.asarray(mascara, dtype=bool)
    if not m.any():
        return []
    borda = np.diff(np.concatenate([[0], m.astype(int), [0]]))
    inicios = np.where(borda == 1)[0]
    fins = np.where(borda == -1)[0] - 1
    return [(int(i), int(f), int(f - i + 1)) for i, f in zip(inicios, fins)]


def tratar_ausentes(df, colunas=VARIAVEIS_FLUXO, ausente=-9999):
    """5.2a - Dado ausente (Sabbatini et al., 2018, Step 1).

    Em todas as colunas numericas, troca `ausente` (-9999) por NaN.
    A interpolacao das falhas curtas e feita so no fim da 5.2 (5.2f),
    depois de todas as remocoes, como no artigo.

    O DataFrame original NAO e alterado: devolve uma copia.

    Retorna (df_qc, resumo, blocos):
      resumo - por coluna de `colunas`: -9999 encontrados, falhas, NaN
      blocos - cada falha encontrada: coluna, inicio, fim, n registros
    """
    df_qc = df.copy()
    numericas = df_qc.select_dtypes('number').columns
    n_ausente = (df_qc[numericas] == ausente).sum()
    df_qc[numericas] = df_qc[numericas].mask(df_qc[numericas] == ausente)

    linhas_resumo, linhas_blocos = [], []
    for col in colunas:
        blocos = _blocos_de_falha(df_qc[col].isna())
        for i, f, n in blocos:
            linhas_blocos.append({
                'coluna': col,
                'inicio_local': str(df_qc['datetime_local'].iloc[i]),
                'fim_local': str(df_qc['datetime_local'].iloc[f]),
                'n_registros': n,
            })
        linhas_resumo.append({
            'coluna': col,
            'n_registros': len(df_qc),
            'n_-9999_encontrados': int(n_ausente[col]),
            'n_falhas_(blocos)': len(blocos),
            'n_NaN': int(df_qc[col].isna().sum()),
            'percentual_NaN': round(100 * df_qc[col].isna().mean(), 3),
            'maior_falha_(registros)': max((b[2] for b in blocos), default=0),
        })
    resumo = pd.DataFrame(linhas_resumo)
    blocos = pd.DataFrame(linhas_blocos, columns=['coluna', 'inicio_local',
                                                  'fim_local', 'n_registros'])
    return df_qc, resumo, blocos


# Limites do projeto EddyPro da Campina (slides da aula, C. S. Farias):
#   completude: ate 10% de amostras ausentes por bloco de 30 min (slide 18)
#   picos: Mauder et al. (2013), aceitos ate 5% (slide 26)
LIMITE_AUSENTES_PCT = 10.0
LIMITE_PICOS_PCT = 5.0


def flag_limite_unico(percentual, limite):
    """Flag do projeto da Campina: 0 se o percentual for <= limite,
    2 (intervalo nao aproveitavel) se for maior."""
    return 0 if percentual <= limite else 2


def flag_por_percentual(percentual):
    """Flag da Tabela 2 de Sabbatini et al. (2018):
    <= 1% -> 0; 1-3% -> 1; > 3% -> 2."""
    if percentual <= 1:
        return 0
    if percentual <= 3:
        return 1
    return 2


def interpolar_falhas_curtas(df_qc, colunas=VARIAVEIS_FLUXO, max_interp=2):
    """5.2f - Preenche por interpolacao linear as falhas com ate
    `max_interp` registros seguidos (o artigo interpola falhas com menos de
    3 registros); falhas maiores continuam NaN. Feita DEPOIS de todas as
    remocoes da 5.2 (ausentes, limites e picos).

    Retorna (df_qc_novo, resumo, blocos).
    """
    df_novo = df_qc.copy()
    linhas_resumo, linhas_blocos = [], []
    for col in colunas:
        blocos = _blocos_de_falha(df_novo[col].isna())
        curtas = [b for b in blocos if b[2] <= max_interp]
        if curtas:
            interpolada = df_novo[col].interpolate(method='linear',
                                                   limit_area='inside')
            j = df_novo.columns.get_loc(col)
            for i, f, _ in curtas:
                df_novo.iloc[i:f + 1, j] = interpolada.iloc[i:f + 1]
        for i, f, n in blocos:
            linhas_blocos.append({
                'coluna': col,
                'inicio_local': str(df_novo['datetime_local'].iloc[i]),
                'fim_local': str(df_novo['datetime_local'].iloc[f]),
                'n_registros': n,
                'tratamento': 'interpolado' if n <= max_interp else 'mantido NaN',
            })
        linhas_resumo.append({
            'coluna': col,
            'n_falhas_(blocos)': len(blocos),
            'n_interpolados': sum(b[2] for b in curtas),
            'n_NaN_restantes': int(df_novo[col].isna().sum()),
            'percentual_NaN_restante': round(100 * df_novo[col].isna().mean(), 3),
        })
    resumo = pd.DataFrame(linhas_resumo)
    blocos = pd.DataFrame(linhas_blocos, columns=['coluna', 'inicio_local',
                                                  'fim_local', 'n_registros',
                                                  'tratamento'])
    return df_novo, resumo, blocos


#%% Controle de qualidade - 5.2b Diagnosticos e sinal do IRGA (so flags)

def flags_diagnostico(df_qc, limites_sinal=(90, 75)):
    """5.2b - Flags do intervalo (Sabbatini et al., 2018, Step 1.7).

    NENHUM registro e removido; so sao geradas duas flags para os 30 min:

    flag_diagnostico : 2 se algum diagnostico indicar erro, senao 0
        - LI-7500DS 'Diagnostic Value': algum dos bits Sync, PLL, Detector
          ou Chopper = 0
        - LI-7500DS 'DS Diagnostic Value': algum bit de problema = 1
          (exceto o bit 3, DIRT, que so repete o aviso de sinal < 80 e
          ja e tratado pela flag de sinal)
        - Sonico 'Anemometer Diagnostics' diferente de 0 (os NaN vindos de
          -9999 sao dado ausente, contados na completude, nao erro)
    flag_sinal : sinal medio do IRGA > 90% -> 0; 75-90% -> 1; < 75% -> 2

    Retorna (flags, resumo): dicionario com as flags e tabela item / valor.
    """
    lim_bom, lim_ruim = limites_sinal

    diag = df_qc['Diagnostic Value'].dropna().astype(int)
    erro_7500 = int(((diag & 0b11110000) != 0b11110000).sum())

    ds = df_qc['DS Diagnostic Value'].dropna().astype(int)
    mascara_ds = sum(2**b for b in BITS_DS_DIAG if b != 3)
    erro_ds = int(((ds & mascara_ds) != 0).sum())

    anem = df_qc['Anemometer Diagnostics'].dropna()
    erro_sonico = int((anem != 0).sum())

    n_erros = erro_7500 + erro_ds + erro_sonico
    flag_diag = 2 if n_erros > 0 else 0

    sinal = df_qc['CO2 Signal Strength'].mean()
    if sinal > lim_bom:
        flag_sinal = 0
    elif sinal >= lim_ruim:
        flag_sinal = 1
    else:
        flag_sinal = 2

    flags = {'flag_diagnostico': flag_diag, 'flag_sinal_irga': flag_sinal,
             'sinal_irga_medio_%': round(sinal, 2)}
    resumo = pd.DataFrame([
        ('Registros com erro no Diagnostic Value (LI-7500DS)', erro_7500),
        ('Registros com erro no DS Diagnostic Value (LI-7500DS, sem o bit DIRT)', erro_ds),
        ('Registros com erro no Anemometer Diagnostics (sonico)', erro_sonico),
        ('flag_diagnostico (0 = sem erro; 2 = algum erro)', flag_diag),
        ('Sinal medio do IRGA no intervalo (%)', round(sinal, 2)),
        ('Sinal minimo do IRGA no intervalo (%)', round(df_qc['CO2 Signal Strength'].min(), 2)),
        (f'flag_sinal_irga (0: > {lim_bom}%; 1: {lim_ruim}-{lim_bom}%; 2: < {lim_ruim}%)', flag_sinal),
        ('Registros removidos nesta etapa', 0),
    ], columns=['item', 'valor'], dtype=object)
    return flags, resumo


#%% Controle de qualidade - 5.2c Limites absolutos

# Faixas fisicas do projeto EddyPro da Campina (slides da aula, slide 28).
# (Sabbatini et al., 2018 usam: w +-10 m/s, Ts -25 a 50 C, H2O 0-140)
LIMITES_ABSOLUTOS = {
    'U (m/s)': (-30, 30),          # horizontal +-30 m/s
    'V (m/s)': (-30, 30),
    'W (m/s)': (-5, 5),            # vertical +-5 m/s
    'T (C)': (10, 50),             # Ts 10-50 C
    'H2O (mmol/mol)': (5, 60),     # H2O 5-60 mmol/mol
}


def aplicar_limites_absolutos(df_qc, limites=LIMITES_ABSOLUTOS):
    """5.2c - Valores fora das faixas fisicas viram NaN.

    Flag de cada variavel pela Tabela 2 do artigo (% removido:
    <= 1% -> 0; 1-3% -> 1; > 3% -> 2); a flag do intervalo e a maior delas.

    Retorna (df_qc_novo, resumo, flag_intervalo).
    """
    df_novo = df_qc.copy()
    linhas = []
    for col, (minimo, maximo) in limites.items():
        x = df_novo[col]
        abaixo = x < minimo
        acima = x > maximo
        fora = abaixo | acima
        df_novo[col] = x.mask(fora)
        pct = 100 * fora.sum() / len(x)
        linhas.append({
            'variavel': col,
            'limite_inferior': minimo,
            'limite_superior': maximo,
            'minimo_encontrado': x.min(),
            'maximo_encontrado': x.max(),
            'n_abaixo': int(abaixo.sum()),
            'n_acima': int(acima.sum()),
            'n_removidos': int(fora.sum()),
            'percentual_removido': round(pct, 3),
            'flag': flag_por_percentual(pct),
        })
    resumo = pd.DataFrame(linhas)
    return df_novo, resumo, int(resumo['flag'].max())


#%% Controle de qualidade - 5.2d Remocao de picos (despiking por MAD)

VARIAVEIS_DESPIKING = ['U (m/s)', 'V (m/s)', 'W (m/s)', 'T (C)',
                       'H2O (mmol/mol)']


def remover_picos_mad(df_qc, colunas=VARIAVEIS_DESPIKING, h=7,
                      limite_pct=LIMITE_PICOS_PCT):
    """5.2d - Despiking pela mediana e MAD (Sabbatini et al., 2018,
    Step 1.3; Mauder et al., 2013), na janela do intervalo (30 min):

        MAD = mediana(|x - mediana(x)|)
        pico: x fora de  mediana +- h * MAD / 0,6745     (h = 7)

    Os picos viram NaN. Flag de cada variavel pelo limite do projeto da
    Campina (slide 26): ate 5% de picos -> 0; acima -> 2. A flag do
    intervalo e a maior delas.

    Retorna (df_qc_novo, resumo, picos, flag_intervalo):
      picos - DataFrame True/False marcando os registros removidos
    """
    df_novo = df_qc.copy()
    picos = pd.DataFrame(False, index=df_qc.index, columns=colunas)
    linhas = []
    for col in colunas:
        x = df_novo[col]
        mediana = x.median()
        mad = (x - mediana).abs().median()
        largura = h * mad / 0.6745
        inferior, superior = mediana - largura, mediana + largura
        pico = (x < inferior) | (x > superior)
        df_novo[col] = x.mask(pico)
        picos[col] = pico
        validos = x.notna().sum()
        pct = 100 * pico.sum() / len(x)
        linhas.append({
            'variavel': col,
            'n_validos_antes': int(validos),
            'mediana': mediana,
            'MAD': mad,
            'desvio_padrao_robusto_(MAD/0.6745)': mad / 0.6745,
            'limite_inferior': inferior,
            'limite_superior': superior,
            'minimo_encontrado': x.min(),
            'maximo_encontrado': x.max(),
            'n_picos_removidos': int(pico.sum()),
            'percentual_removido': round(pct, 3),
            'flag': flag_limite_unico(pct, limite_pct),
        })
    resumo = pd.DataFrame(linhas)
    return df_novo, resumo, picos, int(resumo['flag'].max())


def plot_despiking(df_antes, resumo, picos, titulo, arquivo=None,
                   rotulos=None, cores=None):
    """Series de 10 Hz com as faixas do despiking (linhas tracejadas
    vermelhas) e os registros removidos como pico (x vermelho)."""
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates

    rotulos = rotulos or ROTULOS_10HZ
    cores = cores or CORES_10HZ
    tempo = df_antes['datetime_local']
    colunas = list(resumo['variavel'])

    fig, eixos = plt.subplots(len(colunas), 1,
                              figsize=(10, 1.9 * len(colunas)), sharex=True)
    for ax, (_, lin) in zip(eixos, resumo.iterrows()):
        col = lin['variavel']
        ax.plot(tempo, df_antes[col], color=cores.get(col, 'k'), lw=0.4)
        for lim in (lin['limite_inferior'], lin['limite_superior']):
            ax.axhline(lim, color='#D55E00', lw=1, ls='--')
        if picos[col].any():
            ax.plot(tempo[picos[col]], df_antes.loc[picos[col], col], 'x',
                    color='#D55E00', ms=5)
        ax.set_ylabel(rotulos.get(col, col))
        ax.grid(alpha=0.3)
        ax.margins(x=0)
        ax.text(0.995, 0.10, f"spikes removed: {lin['n_picos_removidos']}",
                transform=ax.transAxes, ha='right', va='bottom', fontsize=9,
                bbox=dict(facecolor='white', edgecolor='none', pad=1))

    fmt = mdates.DateFormatter('%H:%M', tz=tempo.dt.tz)
    eixos[-1].xaxis.set_major_formatter(fmt)
    eixos[-1].xaxis.set_major_locator(
        mdates.MinuteLocator(byminute=range(0, 60, 5), tz=tempo.dt.tz))
    eixos[-1].set_xlabel('Local time (UTC-4)')
    eixos[0].set_title(titulo, loc='left')
    eixos[0].plot([], [], color='#D55E00', lw=1, ls='--',
                  label='Spike limits: median $\\pm$ 7 MAD/0.6745')
    eixos[0].plot([], [], 'x', color='#D55E00', label='Removed as spike')
    eixos[0].legend(loc='upper right', frameon=False, fontsize=9, ncol=2)
    fig.align_ylabels(eixos)
    fig.tight_layout()
    if arquivo is not None:
        fig.savefig(arquivo, dpi=200, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


#%% Controle de qualidade - 5.2e Completude do intervalo e balanco do QC

def completude_e_balanco(df_qc, ausentes_resumo, limites_resumo,
                         picos_resumo, n_esperado=18000,
                         limite_pct=LIMITE_AUSENTES_PCT,
                         colunas=VARIAVEIS_DESPIKING):
    """5.2e - Flag de completude (Sabbatini et al., 2018, Step 1.1) e
    balanco do controle de qualidade.

    Completude: registros ORIGINALMENTE ausentes (linhas que faltam no
    arquivo + valores -9999) em relacao aos `n_esperado` (18000 = 30 min a
    10 Hz). Usa a variavel com mais ausentes. Flag pelo limite do projeto
    da Campina (slide 18): ate 10% ausentes -> 0; acima -> 2.

    Balanco: para cada variavel, quantos registros sairam por cada motivo
    e quantos sobraram validos (antes da interpolacao da 5.2f).

    Retorna (flag, balanco).
    """
    n_linhas = len(df_qc)
    aus = ausentes_resumo.set_index('coluna')['n_-9999_encontrados']
    lim = limites_resumo.set_index('variavel')['n_removidos']
    pic = picos_resumo.set_index('variavel')['n_picos_removidos']

    linhas = []
    for col in colunas:
        faltando_no_arquivo = n_esperado - n_linhas
        ausentes = int(aus.get(col, 0))
        orig = faltando_no_arquivo + ausentes
        validos = int(df_qc[col].notna().sum())
        linhas.append({
            'variavel': col,
            'n_esperado_(30min_x_10Hz)': n_esperado,
            'n_linhas_no_arquivo': n_linhas,
            'n_ausentes_-9999': ausentes,
            'n_originalmente_ausentes': orig,
            'percentual_originalmente_ausente': round(100 * orig / n_esperado, 3),
            'n_removidos_limites': int(lim.get(col, 0)),
            'n_removidos_picos': int(pic.get(col, 0)),
            'n_validos_apos_QC': validos,
            'percentual_valido_apos_QC': round(100 * validos / n_esperado, 3),
        })
    balanco = pd.DataFrame(linhas)
    pct_max = balanco['percentual_originalmente_ausente'].max()
    return flag_limite_unico(pct_max, limite_pct), balanco


#%% 5.3 Rotacao dupla de coordenadas

def rotacao_dupla(df_qc, u='U (m/s)', v='V (m/s)', w='W (m/s)'):
    """5.3 - Rotacao dupla (2D) das componentes do vento (Wilczak et al.,
    2001; Aubinet et al., 2000), opcao do artigo de Sabbatini et al. (2018)
    quando ha menos de 2 meses de dados.

      1a rotacao (em torno de z): alfa = atan2(v_med, u_med)
          u1 =  u cos(alfa) + v sin(alfa)
          v1 = -u sin(alfa) + v cos(alfa)            -> media de v1 = 0
      2a rotacao (em torno do novo y): beta = atan2(w_med, u1_med)
          u2 =  u1 cos(beta) + w sin(beta)
          w2 = -u1 sin(beta) + w cos(beta)           -> media de w2 = 0

    As medias usam so os registros validos (NaN ignorados). As colunas
    originais sao mantidas; as rotacionadas sao acrescentadas como
    'u_rot (m/s)', 'v_rot (m/s)' e 'w_rot (m/s)'.

    Retorna (df_rot, angulos, resumo).
    """
    import numpy as np

    df_rot = df_qc.copy()
    U, V, W = df_rot[u], df_rot[v], df_rot[w]

    alfa = np.arctan2(V.mean(), U.mean())
    u1 = U * np.cos(alfa) + V * np.sin(alfa)
    v1 = -U * np.sin(alfa) + V * np.cos(alfa)

    beta = np.arctan2(W.mean(), u1.mean())
    u2 = u1 * np.cos(beta) + W * np.sin(beta)
    w2 = -u1 * np.sin(beta) + W * np.cos(beta)

    df_rot['u_rot (m/s)'] = u2
    df_rot['v_rot (m/s)'] = v1
    df_rot['w_rot (m/s)'] = w2

    angulos = {'alfa_graus': float(np.degrees(alfa)),
               'beta_graus': float(np.degrees(beta))}

    def soma_var(a, b, c):
        return a.var() + b.var() + c.var()

    resumo = pd.DataFrame([
        ('Angulo alfa (1a rotacao, em torno de z) (graus)', angulos['alfa_graus'], '-'),
        ('Angulo beta (2a rotacao, em torno de y) (graus)', angulos['beta_graus'], '-'),
        ('Media de u (m/s)', U.mean(), u2.mean()),
        ('Media de v (m/s)', V.mean(), v1.mean()),
        ('Media de w (m/s)', W.mean(), w2.mean()),
        ('Velocidade media do vento |(u, v, w)| (m/s)',
         float(np.sqrt(U.mean()**2 + V.mean()**2 + W.mean()**2)), u2.mean()),
        ('Desvio padrao de u (m/s)', U.std(), u2.std()),
        ('Desvio padrao de v (m/s)', V.std(), v1.std()),
        ('Desvio padrao de w (m/s)', W.std(), w2.std()),
        ('Soma das variancias u+v+w (m2/s2) - deve ser igual',
         soma_var(U, V, W), soma_var(u2, v1, w2)),
    ], columns=['item', 'antes_da_rotacao', 'depois_da_rotacao'],
        dtype=object)
    return df_rot, angulos, resumo


def plot_rotacao(df_rot, angulos, titulo, arquivo=None):
    """Vista de cima do vento horizontal de 10 Hz antes (eixos do sonico) e
    depois da rotacao dupla, com o vetor do vento medio."""
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib.patches import Arc

    U, V = df_rot['U (m/s)'], df_rot['V (m/s)']
    Ur, Vr = df_rot['u_rot (m/s)'], df_rot['v_rot (m/s)']
    lim = 1.05 * np.nanmax(np.abs(np.r_[U, V, Ur, Vr]))

    fig, eixos = plt.subplots(1, 2, figsize=(10, 5.2))
    paineis = [
        (eixos[0], U, V, 'a) Sonic coordinates (before)', 'u', 'v'),
        (eixos[1], Ur, Vr, 'b) After double rotation', "u$_{rot}$", "v$_{rot}$"),
    ]
    for ax, x, y, nome, rx, ry in paineis:
        ax.axhline(0, color='0.3', lw=0.8)
        ax.axvline(0, color='0.3', lw=0.8)
        ax.plot(x, y, '.', ms=1.5, color='#0072B2', alpha=0.15, rasterized=True)
        xm, ym = np.nanmean(x), np.nanmean(y)
        xm_txt, ym_txt = round(xm, 2) + 0.0, round(ym, 2) + 0.0
        n_val = int((x.notna() & y.notna()).sum())
        ax.annotate('', xy=(xm, ym), xytext=(0, 0),
                    arrowprops=dict(arrowstyle='-|>', color='#D55E00', lw=2.5,
                                    mutation_scale=18))
        ax.plot([], [], '-', color='#D55E00', lw=2.5,
                label=f'30-min mean wind ({rx}={xm_txt:.2f}, {ry}={ym_txt:.2f} m s$^{{-1}}$)')
        ax.plot([], [], '.', color='#0072B2', ms=6,
                label=f'10 Hz records ({n_val:,})'.replace(',', ' '))
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect('equal')
        ax.set_xlabel(f'{rx} (m s$^{{-1}}$)')
        ax.set_ylabel(f'{ry} (m s$^{{-1}}$)')
        ax.set_title(nome, loc='left', fontsize=11)
        ax.grid(alpha=0.3)
        ax.legend(loc='lower left', frameon=False, fontsize=8.5)

    alfa = angulos['alfa_graus']
    eixos[0].add_patch(Arc((0, 0), 3.0, 3.0, theta1=0, theta2=alfa,
                           color='0.2', lw=1.2))
    eixos[0].text(1.1, 1.3, f'α = {alfa:.1f}°', fontsize=10)
    eixos[1].text(0.97, 0.96, f'β = {angulos["beta_graus"]:.2f}° (2nd rotation,\n'
                  'vertical plane: too small to see)', transform=eixos[1].transAxes,
                  ha='right', va='top', fontsize=8.5)
    fig.suptitle(titulo, x=0.01, ha='left', fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    if arquivo is not None:
        fig.savefig(arquivo, dpi=200, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


#%% 5.4 Variaveis de cada registro, medias e flutuacoes

# Constantes da folha de equacoes
RD = 287.05       # J kg-1 K-1
CPD = 1004.67     # J kg-1 K-1
P0 = 1000.0       # hPa
EPS = 0.622


def variaveis_e_flutuacoes(df_rot, col_T='T (C)', col_h2o='H2O (mmol/mol)',
                           col_p='Pressure (kPa)'):
    """5.4 - Variaveis de cada registro (folha de equacoes), medias de
    30 min (media em bloco) e flutuacoes.

    Para cada registro de 10 Hz:
      p  [hPa] = Pressure (kPa) * 10
      T  [K]   = T sonica (C) + 273,15
      e  [hPa] = fracao molar de H2O (mol/mol) * p
      q  [kg/kg] = eps e / (p - (1 - eps) e)
      theta [K]  = T (p0 / p) ** (Rd / cp),  com cp = cpd (1 + 0,84 q_med)

    Medias (media em bloco nos 30 min, NaN ignorados) e flutuacoes:
      x' = x - media(x)   para u_rot, w_rot, theta e q

    Retorna (df_f, medias, resumo):
      df_f   - copia de df_rot com as novas colunas
      medias - dicionario com as medias usadas na 5.5
      resumo - tabela com medias e desvios padrao
    """
    df_f = df_rot.copy()
    p = df_f[col_p] * 10.0
    T = df_f[col_T] + 273.15
    e = df_f[col_h2o] / 1000.0 * p
    q = EPS * e / (p - (1 - EPS) * e)

    q_med = q.mean()
    cp = CPD * (1 + 0.84 * q_med)
    theta = T * (P0 / p) ** (RD / cp)

    df_f['p (hPa)'] = p
    df_f['T (K)'] = T
    df_f['e (hPa)'] = e
    df_f['q (kg/kg)'] = q
    df_f['theta (K)'] = theta

    pares = {"u'": 'u_rot (m/s)', "w'": 'w_rot (m/s)',
             "theta'": 'theta (K)', "q'": 'q (kg/kg)'}
    medias = {
        'u_med (m/s)': df_f['u_rot (m/s)'].mean(),
        'w_med (m/s)': df_f['w_rot (m/s)'].mean(),
        'T_med (K)': T.mean(),
        'p_med (hPa)': p.mean(),
        'e_med (hPa)': e.mean(),
        'q_med (kg/kg)': q_med,
        'theta_med (K)': theta.mean(),
        'cp_usado_no_theta (J/kg/K)': cp,
    }
    for nome, col in pares.items():
        df_f[nome] = df_f[col] - df_f[col].mean()

    linhas = []
    for nome, col in pares.items():
        linhas.append({
            'variavel': col,
            'media_30min': df_f[col].mean(),
            'flutuacao': nome,
            'media_da_flutuacao_(deve_ser_~0)': df_f[nome].mean(),
            'desvio_padrao_da_flutuacao': df_f[nome].std(),
            'n_validos': int(df_f[nome].notna().sum()),
        })
    resumo = pd.DataFrame(linhas)
    return df_f, medias, resumo


def plot_flutuacoes(df_f, titulo, arquivo=None, zoom=None):
    """Flutuacoes w', theta' e q' nos 30 min (coluna da esquerda) e num
    trecho curto `zoom` = (inicio, fim) em hora local (coluna da direita)."""
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates

    series = [("w'", "w' (m s$^{-1}$)", '#009E73', 1),
              ("theta'", "θ' (K)", '#D55E00', 1),
              ("q'", "q' (g kg$^{-1}$)", '#CC79A7', 1000)]
    tempo = df_f['datetime_local']
    tz = tempo.dt.tz
    fig, eixos = plt.subplots(3, 2, figsize=(11, 6.6), sharex='col',
                              gridspec_kw={'width_ratios': [2, 1]})
    if zoom is not None:
        z0 = pd.Timestamp(zoom[0], tz=tz)
        z1 = pd.Timestamp(zoom[1], tz=tz)
        noz = (tempo >= z0) & (tempo <= z1)
    for i, (col, rot, cor, fator) in enumerate(series):
        y = df_f[col] * fator
        for j, ax in enumerate(eixos[i]):
            if j == 1 and zoom is None:
                ax.set_visible(False)
                continue
            sel = slice(None) if j == 0 else noz
            ax.plot(tempo[sel], y[sel], color=cor, lw=0.4 if j == 0 else 0.8)
            ax.axhline(0, color='0.3', lw=0.8)
            ax.grid(alpha=0.3)
            ax.margins(x=0)
            if j == 0:
                ax.set_ylabel(rot)
                if zoom is not None:
                    ax.axvspan(z0, z1, color='0.85', zorder=0)
    for j, passo in enumerate([5, 1]):
        ax = eixos[-1][j]
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M', tz=tz))
        ax.xaxis.set_major_locator(
            mdates.MinuteLocator(byminute=range(0, 60, passo), tz=tz))
        ax.set_xlabel('Local time (UTC-4)')
    eixos[0][0].set_title('a) 30 min (shaded = zoom)', loc='left', fontsize=10)
    if zoom is not None:
        eixos[0][1].set_title('b) Zoom: w\' rises with θ\' and q\'',
                              loc='left', fontsize=10)
    fig.suptitle(titulo, x=0.01, ha='left', fontsize=12)
    fig.align_ylabels(eixos[:, 0])
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    if arquivo is not None:
        fig.savefig(arquivo, dpi=200, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


#%% 5.5 Covariancias e fluxos (folha de equacoes)

def covariancia(a, b):
    """Covariancia com divisao por N-1, usando so os registros em que as
    duas variaveis sao validas."""
    import numpy as np
    m = a.notna() & b.notna()
    x, y = a[m], b[m]
    return float(((x - x.mean()) * (y - y.mean())).sum() / (m.sum() - 1)), int(m.sum())


def calcular_fluxos(df_f, medias):
    """5.5 - Covariancias e fluxos (folha de equacoes do professor):

      cov(w,x) = soma[(w - w_med)(x - x_med)] / (N - 1)
      rho = p / [Rd T (1 + 0,61 q)]       (p em Pa, T em K; medias)
      cp  = cpd (1 + 0,84 q)
      Lv  = (2,501 - 0,00237 T[C]) * 10^6
      H   = rho cp cov(w, theta)          [W m-2]
      LE  = rho Lv cov(w, q)              [W m-2]
      tau = -rho cov(u, w)                [N m-2]

    Usa u e w ja rotacionados (5.3) e theta com a T sonica (5.4).
    Retorna (fluxos, resumo).
    """
    cov_wtheta, n_h = covariancia(df_f['w_rot (m/s)'], df_f['theta (K)'])
    cov_wq, n_le = covariancia(df_f['w_rot (m/s)'], df_f['q (kg/kg)'])
    cov_uw, n_tau = covariancia(df_f['u_rot (m/s)'], df_f['w_rot (m/s)'])

    p_pa = medias['p_med (hPa)'] * 100.0
    T_k = medias['T_med (K)']
    q = medias['q_med (kg/kg)']
    rho = p_pa / (RD * T_k * (1 + 0.61 * q))
    cp = CPD * (1 + 0.84 * q)
    Lv = (2.501 - 0.00237 * (T_k - 273.15)) * 1e6

    fluxos = {
        "cov_w_theta (K m/s)": cov_wtheta,
        "cov_w_q (kg/kg m/s)": cov_wq,
        "cov_u_w (m2/s2)": cov_uw,
        'rho (kg/m3)': rho,
        'cp (J/kg/K)': cp,
        'Lv (J/kg)': Lv,
        'H (W/m2)': rho * cp * cov_wtheta,
        'LE (W/m2)': rho * Lv * cov_wq,
        'Tau (N/m2)': -rho * cov_uw,
        'n_registros_H': n_h,
        'n_registros_LE': n_le,
        'n_registros_Tau': n_tau,
    }
    resumo = pd.Series(fluxos, name='valor', dtype=object).rename_axis('grandeza').reset_index()
    return fluxos, resumo


def comparar_com_eddypro(fluxos, medias, linha_ep):
    """Tabela lado a lado: nosso calculo (folha) x EddyPro para o mesmo
    intervalo de 30 min. Obs.: o EddyPro guarda Tau = rho*cov(u,w), com o
    sinal contrario ao da folha (tau = -rho*cov(u,w))."""
    import numpy as np
    itens = [
        ('H (W/m2)', fluxos['H (W/m2)'], linha_ep['H']),
        ('LE (W/m2)', fluxos['LE (W/m2)'], linha_ep['LE']),
        ('Tau (N/m2) - sinal da folha', fluxos['Tau (N/m2)'], -linha_ep['Tau']),
        ('Tau como gravado no EddyPro', -fluxos['Tau (N/m2)'], linha_ep['Tau']),
        ('Velocidade do vento (m/s)', medias['u_med (m/s)'], linha_ep['wind_speed']),
        ('Densidade do ar rho (kg/m3)', fluxos['rho (kg/m3)'], linha_ep['air_density']),
        ('cp (J/kg/K)', fluxos['cp (J/kg/K)'], linha_ep['air_heat_capacity']),
        ('Temperatura usada (K)', medias['T_med (K)'], linha_ep['air_temperature']),
        ('Temperatura sonica media (K)', medias['T_med (K)'], linha_ep['sonic_temperature']),
        ('Pressao (hPa)', medias['p_med (hPa)'], linha_ep['air_pressure'] / 100),
        ('Umidade especifica q (kg/kg)', medias['q_med (kg/kg)'], linha_ep['specific_humidity']),
    ]
    t = pd.DataFrame(itens, columns=['grandeza', 'nosso_calculo', 'eddypro'])
    t['diferenca'] = t['nosso_calculo'] - t['eddypro']
    t['diferenca_%'] = 100 * t['diferenca'] / t['eddypro'].abs()
    t['flag_eddypro'] = pd.Series([''] * len(t), dtype=object)
    for i, nome in [(0, 'qc_H'), (1, 'qc_LE'), (2, 'qc_Tau'), (3, 'qc_Tau')]:
        t.loc[i, 'flag_eddypro'] = int(linha_ep[nome])
    return t


#%% VERSAO SIMPLES - um arquivo .asc -> uma linha de fluxos de 30 min
# Sem controle de qualidade: so -9999 -> NaN (dado ausente) e rotacao dupla.

def processar_arquivo_simples(caminho):
    """Calcula os fluxos de um arquivo .asc (30 min) pela folha de equacoes:

      1) le o arquivo (ler_asc)
      2) -9999 -> NaN (tratar_ausentes)  [nao e controle de qualidade:
         -9999 e o codigo de 'sem dado']
      3) rotacao dupla (rotacao_dupla)
      4) theta (T sonica), e, q, medias e flutuacoes (variaveis_e_flutuacoes)
      5) covariancias e H, LE, Tau (calcular_fluxos)

    Tambem guarda o numero de -9999 de cada variavel e os desvios padrao
    de 10 Hz (u, v, w ja rotacionados; T sonica; H2O) do intervalo.

    Retorna um dicionario = uma linha da tabela de 30 min.
    """
    import numpy as np

    df, _ = ler_asc(caminho)
    df_qc, aus, _ = tratar_ausentes(df)
    df_rot, ang, _ = rotacao_dupla(df_qc)
    df_f, med, _ = variaveis_e_flutuacoes(df_rot)
    flx, _ = calcular_fluxos(df_f, med)

    # -9999 por variavel e desvios padrao de 10 Hz (intensidade da turbulencia)
    aus9999 = aus.set_index('coluna')['n_-9999_encontrados']
    dps = {
        'dp_u (m/s)': df_rot['u_rot (m/s)'].std(),
        'dp_v (m/s)': df_rot['v_rot (m/s)'].std(),
        'dp_w (m/s)': df_rot['w_rot (m/s)'].std(),
        'dp_T_sonica (C)': df_rot['T (C)'].std(),
        'dp_H2O (mmol/mol)': df_rot['H2O (mmol/mol)'].std(),
    }

    ini_utc = inicio_pelo_nome(caminho)
    fim_utc = ini_utc + pd.Timedelta(minutes=30)
    ini_loc = ini_utc.tz_convert(FUSO_LOCAL)
    fim_loc = fim_utc.tz_convert(FUSO_LOCAL)
    n_aus = int(aus['n_NaN'].max())
    rho = flx['rho (kg/m3)']

    return {
        'arquivo': Path(caminho).name,
        'date_local': f'{ini_loc:%Y-%m-%d}',
        'time_start_local': f'{ini_loc:%H:%M}',
        'time_end_local': f'{fim_loc:%H:%M}',
        'date_utc': f'{ini_utc:%Y-%m-%d}',
        'time_start_utc': f'{ini_utc:%H:%M}',
        'time_end_utc': f'{fim_utc:%H:%M}',
        'n_registros': len(df),
        'n_ausentes_-9999': n_aus,
        'percentual_ausente': round(100 * n_aus / 18000, 3),
        'n_-9999_u': int(aus9999['U (m/s)']),
        'n_-9999_v': int(aus9999['V (m/s)']),
        'n_-9999_w': int(aus9999['W (m/s)']),
        'n_-9999_T_sonica': int(aus9999['T (C)']),
        'n_-9999_H2O': int(aus9999['H2O (mmol/mol)']),
        'n_-9999_pressao': int(aus9999['Pressure (kPa)']),
        'alfa_graus': ang['alfa_graus'],
        'beta_graus': ang['beta_graus'],
        'vento_medio (m/s)': med['u_med (m/s)'],
        'T_sonica_media (C)': med['T_med (K)'] - 273.15,
        'p_media (hPa)': med['p_med (hPa)'],
        'q_media (kg/kg)': med['q_med (kg/kg)'],
        **dps,
        'rho (kg/m3)': rho,
        'cp (J/kg/K)': flx['cp (J/kg/K)'],
        'Lv (J/kg)': flx['Lv (J/kg)'],
        'cov_w_theta (K m/s)': flx['cov_w_theta (K m/s)'],
        'cov_w_q (kg/kg m/s)': flx['cov_w_q (kg/kg m/s)'],
        'cov_u_w (m2/s2)': flx['cov_u_w (m2/s2)'],
        'H (W/m2)': flx['H (W/m2)'],
        'LE (W/m2)': flx['LE (W/m2)'],
        'Tau_folha (N/m2)': flx['Tau (N/m2)'],             # -rho*cov(u,w)
        'Tau_conv_eddypro (N/m2)': -flx['Tau (N/m2)'],     # rho*cov(u,w)
        'u_star (m/s)': float(np.sqrt(abs(flx['Tau (N/m2)']) / rho)),
    }


def processar_pasta(arquivos, funcao=processar_arquivo_simples):
    """Aplica `funcao` a cada arquivo, um de cada vez (le, calcula, guarda
    uma linha, descarta). Um arquivo com erro nao interrompe o laco: o erro
    fica registrado na tabela `erros`.

    Retorna (tabela, erros).
    """
    import time
    linhas, erros = [], []
    t0 = time.perf_counter()
    for i, arq in enumerate(arquivos, start=1):
        try:
            linhas.append(funcao(arq))
        except Exception as erro:                       # noqa: BLE001
            erros.append({'arquivo': Path(arq).name, 'erro': repr(erro)})
        if i % 25 == 0 or i == len(arquivos):
            print(f'  {i}/{len(arquivos)} arquivos '
                  f'({time.perf_counter() - t0:.0f} s)')
    tabela = pd.DataFrame(linhas)
    erros = pd.DataFrame(erros, columns=['arquivo', 'erro'])
    return tabela, erros


#%% Tabela de 30 min separada por etapa do calculo

# Colunas que identificam a meia hora (repetidas em todas as tabelas)
COLUNAS_ID = ['arquivo', 'date_local', 'time_start_local', 'time_end_local']

# Etapa do calculo -> (nome do arquivo, colunas da tabela 01)
ETAPAS_TABELA_30MIN = {
    'etapa1': ('01_etapa1_dado_ausente_-9999.csv',
               ['n_registros', 'n_ausentes_-9999', 'percentual_ausente',
                'n_-9999_u', 'n_-9999_v', 'n_-9999_w', 'n_-9999_T_sonica',
                'n_-9999_H2O', 'n_-9999_pressao']),
    'etapa2': ('02_etapa2_rotacao_dupla.csv',
               ['alfa_graus', 'beta_graus', 'vento_medio (m/s)',
                'dp_u (m/s)', 'dp_v (m/s)', 'dp_w (m/s)']),
    'etapa3': ('03_etapa3_medias_30min.csv',
               ['T_sonica_media (C)', 'p_media (hPa)', 'q_media (kg/kg)',
                'dp_T_sonica (C)', 'dp_H2O (mmol/mol)']),
    'etapa4': ('04_etapa4_covariancias.csv',
               ['cov_w_theta (K m/s)', 'cov_w_q (kg/kg m/s)',
                'cov_u_w (m2/s2)']),
    'etapa5': ('05_etapa5_propriedades_do_ar.csv',
               ['rho (kg/m3)', 'cp (J/kg/K)', 'Lv (J/kg)']),
    'etapa6': ('06_etapa6_fluxos.csv',
               ['H (W/m2)', 'LE (W/m2)', 'Tau_folha (N/m2)',
                'Tau_conv_eddypro (N/m2)', 'u_star (m/s)']),
}


def dividir_por_etapa(tabela, etapas=ETAPAS_TABELA_30MIN):
    """Separa a tabela de 30 min (01_fluxos_30min_simples.csv) em uma
    tabela por etapa do calculo. Cada tabela repete as colunas de
    identificacao da meia hora (COLUNAS_ID).

    Confere se toda coluna da tabela original foi para alguma etapa.

    Retorna {nome_do_arquivo: DataFrame}.
    """
    usadas = set(COLUNAS_ID) | {'date_utc', 'time_start_utc', 'time_end_utc'}
    saida = {}
    for nome, colunas in etapas.values():
        saida[nome] = tabela[COLUNAS_ID + colunas]
        usadas |= set(colunas)
    sobra = [c for c in tabela.columns if c not in usadas]
    if sobra:
        print('Aviso: colunas que nao entraram em nenhuma etapa:', sobra)
    return saida


#%% Serie temporal de 10 Hz do periodo inteiro (versao simples)

# Variaveis da serie temporal (colunas do .asc), na ordem dos paineis
COLUNAS_SERIE = ['U (m/s)', 'V (m/s)', 'W (m/s)', 'T (C)',
                 'CO2 (umol/mol)', 'H2O (mmol/mol)', 'CO2 Signal Strength']
ROTULOS_SERIE = {**ROTULOS_10HZ,
                 'CO2 (umol/mol)': 'CO$_2$ (µmol mol$^{-1}$)',
                 'CO2 Signal Strength': 'IRGA signal (%)'}
CORES_SERIE = {**CORES_10HZ,
               'CO2 (umol/mol)': '#000000',
               'CO2 Signal Strength': '#E69F00'}


def ler_serie_periodo(arquivos, colunas=COLUNAS_SERIE, ausente=-9999):
    """Junta os registros de 10 Hz de todos os arquivos do periodo, so com
    as `colunas` pedidas (leitura com usecols, em float32, para pesar pouco).

    Unico tratamento: -9999 -> NaN (o mesmo da versao simples).
    Depois de cada arquivo entra uma linha vazia (NaN), para a linha do
    grafico nao ligar um intervalo ao seguinte quando falta um arquivo.

    Retorna um DataFrame com indice = horario local de cada registro.
    """
    import time
    import numpy as np

    partes = []
    t0 = time.perf_counter()
    for i, arq in enumerate(arquivos, start=1):
        df = pd.read_csv(arq, sep='\t', skiprows=N_LINHAS_CABECALHO,
                         usecols=['Seconds', 'Nanoseconds'] + list(colunas))
        tempo = pd.to_datetime(df['Seconds'] * 1_000_000_000 + df['Nanoseconds'],
                               unit='ns', utc=True)
        dados = df[list(colunas)].astype('float32')
        dados = dados.mask(dados == ausente)
        dados.index = tempo
        # linha vazia 0,05 s depois do ultimo registro (quebra a linha)
        quebra = pd.DataFrame(np.nan, columns=dados.columns, dtype='float32',
                              index=[tempo.iloc[-1] + pd.Timedelta(milliseconds=50)])
        partes += [dados, quebra]
        if i % 25 == 0 or i == len(arquivos):
            print(f'  {i}/{len(arquivos)} arquivos lidos '
                  f'({time.perf_counter() - t0:.0f} s)')
    serie = pd.concat(partes)
    serie.index = serie.index.tz_convert(FUSO_LOCAL)
    serie.index.name = 'datetime_local'
    return serie


def plot_serie_periodo(serie, titulo, arquivo=None, colunas=None,
                       rotulos=None, cores=None):
    """Serie temporal de 10 Hz do periodo, uma variavel por painel, com
    todos os registros (sem filtro). As linhas sao rasterizadas para o
    arquivo nao ficar pesado."""
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates

    colunas = colunas or [c for c in COLUNAS_SERIE if c in serie.columns]
    rotulos = rotulos or ROTULOS_SERIE
    cores = cores or CORES_SERIE
    # horario local sem fuso -> numero de dias do matplotlib (conversao
    # vetorizada; com fuso, o matplotlib converte registro por registro e
    # fica muito lento com milhoes de pontos)
    x = mdates.date2num(serie.index.tz_localize(None).values)

    fig, eixos = plt.subplots(len(colunas), 1,
                              figsize=(12, 1.55 * len(colunas)), sharex=True)
    for ax, col in zip(eixos, colunas):
        ax.plot(x, serie[col].values, color=cores.get(col, 'k'), lw=0.3,
                rasterized=True)
        ax.set_ylabel(rotulos.get(col, col))
        ax.grid(alpha=0.3)
        ax.margins(x=0.005)

    eixos[-1].xaxis.set_major_locator(mdates.DayLocator())
    eixos[-1].xaxis.set_minor_locator(mdates.HourLocator(byhour=[6, 12, 18]))
    eixos[-1].xaxis.set_major_formatter(mdates.DateFormatter('%d/%m'))
    eixos[-1].set_xlabel('Local time (UTC-4)')
    eixos[0].set_title(titulo, loc='left')
    fig.align_ylabels(eixos)
    fig.tight_layout()
    if arquivo is not None:
        fig.savefig(arquivo, dpi=200, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


#%% 5.6 Versao completa: um arquivo de 30 min -> uma linha (com flags de QC)

def processar_arquivo_completo(caminho):
    """Calcula os fluxos de um arquivo .asc (30 min) com o controle de
    qualidade completo, na mesma ordem das celulas 5.2a a 5.5:

      5.2a -9999 -> NaN                    (tratar_ausentes)
      5.2b flags de diagnostico e sinal    (flags_diagnostico)
      5.2c limites absolutos               (aplicar_limites_absolutos)
      5.2d picos (mediana e MAD)           (remover_picos_mad)
      5.2e completude                      (completude_e_balanco)
      5.2f interpolacao das falhas curtas  (interpolar_falhas_curtas)
      5.3  rotacao dupla                   (rotacao_dupla)
      5.4  theta, e, q, medias, flutuacoes (variaveis_e_flutuacoes)
      5.5  covariancias, H, LE, Tau        (calcular_fluxos)

    As flags viram colunas. flag_geral = a maior das cinco flags
    (diagnostico, sinal do IRGA, limites, picos, completude).

    Retorna um dicionario = uma linha da tabela de 30 min.
    """
    import numpy as np

    df, _ = ler_asc(caminho)
    df_qc, aus, _ = tratar_ausentes(df)                              # 5.2a
    flags_diag, _ = flags_diagnostico(df_qc)                         # 5.2b
    df_qc, lim, flag_lim = aplicar_limites_absolutos(df_qc)          # 5.2c
    df_qc, pic, _, flag_pic = remover_picos_mad(df_qc)               # 5.2d
    flag_comp, bal = completude_e_balanco(df_qc, aus, lim, pic)      # 5.2e
    df_qc, interp, _ = interpolar_falhas_curtas(df_qc)               # 5.2f
    df_rot, ang, _ = rotacao_dupla(df_qc)                            # 5.3
    df_f, med, _ = variaveis_e_flutuacoes(df_rot)                    # 5.4
    flx, _ = calcular_fluxos(df_f, med)                              # 5.5

    flag_geral = max(flags_diag['flag_diagnostico'],
                     flags_diag['flag_sinal_irga'], flag_lim, flag_pic,
                     flag_comp)

    ini_utc = inicio_pelo_nome(caminho)
    fim_utc = ini_utc + pd.Timedelta(minutes=30)
    ini_loc = ini_utc.tz_convert(FUSO_LOCAL)
    fim_loc = fim_utc.tz_convert(FUSO_LOCAL)
    n_aus = int(aus['n_NaN'].max())
    rho = flx['rho (kg/m3)']

    return {
        'arquivo': Path(caminho).name,
        'date_local': f'{ini_loc:%Y-%m-%d}',
        'time_start_local': f'{ini_loc:%H:%M}',
        'time_end_local': f'{fim_loc:%H:%M}',
        'date_utc': f'{ini_utc:%Y-%m-%d}',
        'time_start_utc': f'{ini_utc:%H:%M}',
        'time_end_utc': f'{fim_utc:%H:%M}',
        # 5.2a dado ausente
        'n_registros': len(df),
        'n_ausentes_-9999': n_aus,
        'percentual_ausente': round(100 * n_aus / 18000, 3),
        # 5.2b a 5.2f controle de qualidade
        'flag_diagnostico': flags_diag['flag_diagnostico'],
        'sinal_irga_medio (%)': flags_diag['sinal_irga_medio_%'],
        'flag_sinal_irga': flags_diag['flag_sinal_irga'],
        'n_fora_dos_limites': int(lim['n_removidos'].sum()),
        'pct_fora_dos_limites_max': float(lim['percentual_removido'].max()),
        'flag_limites': flag_lim,
        'n_picos': int(pic['n_picos_removidos'].sum()),
        'pct_picos_max': float(pic['percentual_removido'].max()),
        'flag_picos': flag_pic,
        'pct_originalmente_ausente_max':
            float(bal['percentual_originalmente_ausente'].max()),
        'flag_completude': flag_comp,
        'n_interpolados': int(interp['n_interpolados'].sum()),
        'pct_NaN_restante_max': float(interp['percentual_NaN_restante'].max()),
        'flag_geral': flag_geral,
        # 5.3 rotacao
        'alfa_graus': ang['alfa_graus'],
        'beta_graus': ang['beta_graus'],
        'vento_medio (m/s)': med['u_med (m/s)'],
        'dp_u (m/s)': df_rot['u_rot (m/s)'].std(),
        'dp_v (m/s)': df_rot['v_rot (m/s)'].std(),
        'dp_w (m/s)': df_rot['w_rot (m/s)'].std(),
        # 5.4 medias
        'T_sonica_media (C)': med['T_med (K)'] - 273.15,
        'p_media (hPa)': med['p_med (hPa)'],
        'q_media (kg/kg)': med['q_med (kg/kg)'],
        'dp_T_sonica (C)': df_rot['T (C)'].std(),
        'dp_H2O (mmol/mol)': df_rot['H2O (mmol/mol)'].std(),
        # 5.5 covariancias, propriedades do ar e fluxos
        'cov_w_theta (K m/s)': flx['cov_w_theta (K m/s)'],
        'cov_w_q (kg/kg m/s)': flx['cov_w_q (kg/kg m/s)'],
        'cov_u_w (m2/s2)': flx['cov_u_w (m2/s2)'],
        'rho (kg/m3)': rho,
        'cp (J/kg/K)': flx['cp (J/kg/K)'],
        'Lv (J/kg)': flx['Lv (J/kg)'],
        'H (W/m2)': flx['H (W/m2)'],
        'LE (W/m2)': flx['LE (W/m2)'],
        'Tau_folha (N/m2)': flx['Tau (N/m2)'],             # -rho*cov(u,w)
        'Tau_conv_eddypro (N/m2)': -flx['Tau (N/m2)'],     # rho*cov(u,w)
        'u_star (m/s)': float(np.sqrt(abs(flx['Tau (N/m2)']) / rho)),
    }


# Tabela de 30 min da versao completa separada por etapa
ETAPAS_TABELA_COMPLETA = {
    'etapa1': ('01_etapa1_dado_ausente_-9999.csv',
               ['n_registros', 'n_ausentes_-9999', 'percentual_ausente']),
    'etapa2': ('02_etapa2_controle_de_qualidade.csv',
               ['flag_diagnostico', 'sinal_irga_medio (%)', 'flag_sinal_irga',
                'n_fora_dos_limites', 'pct_fora_dos_limites_max',
                'flag_limites', 'n_picos', 'pct_picos_max', 'flag_picos',
                'pct_originalmente_ausente_max', 'flag_completude',
                'n_interpolados', 'pct_NaN_restante_max', 'flag_geral']),
    'etapa3': ('03_etapa3_rotacao_dupla.csv',
               ['alfa_graus', 'beta_graus', 'vento_medio (m/s)',
                'dp_u (m/s)', 'dp_v (m/s)', 'dp_w (m/s)']),
    'etapa4': ('04_etapa4_medias_30min.csv',
               ['T_sonica_media (C)', 'p_media (hPa)', 'q_media (kg/kg)',
                'dp_T_sonica (C)', 'dp_H2O (mmol/mol)']),
    'etapa5': ('05_etapa5_covariancias.csv',
               ['cov_w_theta (K m/s)', 'cov_w_q (kg/kg m/s)',
                'cov_u_w (m2/s2)']),
    'etapa6': ('06_etapa6_propriedades_do_ar.csv',
               ['rho (kg/m3)', 'cp (J/kg/K)', 'Lv (J/kg)']),
    'etapa7': ('07_etapa7_fluxos.csv',
               ['H (W/m2)', 'LE (W/m2)', 'Tau_folha (N/m2)',
                'Tau_conv_eddypro (N/m2)', 'u_star (m/s)', 'flag_geral']),
}

COLUNAS_FLAG_QC = ['flag_diagnostico', 'flag_sinal_irga', 'flag_limites',
                   'flag_picos', 'flag_completude', 'flag_geral']


def resumo_flags(tabela, colunas=COLUNAS_FLAG_QC):
    """Quantas meias horas ficaram com flag 0, 1 e 2 em cada teste."""
    linhas = []
    for col in colunas:
        cont = tabela[col].value_counts()
        n = len(tabela)
        linha = {'teste': col}
        for f in (0, 1, 2):
            linha[f'n_flag_{f}'] = int(cont.get(f, 0))
            linha[f'pct_flag_{f}'] = round(100 * cont.get(f, 0) / n, 1)
        linhas.append(linha)
    return pd.DataFrame(linhas)
