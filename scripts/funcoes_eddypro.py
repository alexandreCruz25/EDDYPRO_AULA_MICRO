# -*- coding: utf-8 -*-
"""
Funcoes para ler e conferir o full_output do EddyPro.
Usadas igualmente para o periodo CHUVOSO e SECO.
"""

import pandas as pd

from config import FUSO_ORIGEM, FUSO_LOCAL, LATITUDE, LONGITUDE


def ler_full_output(caminho):
    """
    Le o arquivo eddypro_..._full_output_....csv.

    Estrutura do arquivo:
      linha 1 -> grupos de variaveis (ignorada)
      linha 2 -> nomes das colunas   (usada como cabecalho)
      linha 3 -> unidades            (guardada a parte)

    Retorna
    -------
    df : DataFrame indexado pela data/hora LOCAL (fim do intervalo de 30 min,
         que e a convencao do EddyPro), com -9999 convertido em NaN.
    unidades : Series com a unidade de cada coluna.
    """
    df = pd.read_csv(caminho, skiprows=[0, 2], na_values=[-9999, '-9999'],
                     low_memory=False)
    unidades = pd.read_csv(caminho, skiprows=[0], nrows=1).iloc[0]

    # Data/hora: o EddyPro marca o FIM do intervalo, no fuso dos dados (UTC)
    dt_utc = pd.to_datetime(df['date'] + ' ' + df['time'],
                            format='%Y-%m-%d %H:%M').dt.tz_localize(FUSO_ORIGEM)
    tempo = pd.DataFrame({'datetime_utc': dt_utc,
                          'datetime_local': dt_utc.dt.tz_convert(FUSO_LOCAL)})
    df = pd.concat([tempo, df], axis=1)
    df = df.set_index('datetime_local').sort_index().copy()

    # Dia/noite calculado aqui pela elevacao do sol no CENTRO do intervalo.
    # A coluna 'daytime' do EddyPro esta deslocada 4 h: o projeto trata o
    # horario dos arquivos (UTC) como se fosse hora local.
    centro_utc = df['datetime_utc'] - pd.Timedelta('15min')
    df['elev_solar'] = elevacao_solar(centro_utc, LATITUDE, LONGITUDE)
    df['dia'] = (df['elev_solar'] > 0).astype(int)   # 1 = dia, 0 = noite

    return df, unidades


def elevacao_solar(tempo_utc, lat, lon):
    """Elevacao do sol (graus) para horarios em UTC (formulas da NOAA)."""
    import numpy as np
    t = pd.DatetimeIndex(tempo_utc)
    doy = t.dayofyear.values
    hora = t.hour.values + t.minute.values / 60
    g = 2 * np.pi / 365 * (doy - 1 + (hora - 12) / 24)
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g)
            - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
            - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                    - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    hora_solar = hora * 60 + eqt + 4 * lon          # minutos
    angulo_h = np.radians(hora_solar / 4 - 180)
    phi = np.radians(lat)
    sen_elev = (np.sin(phi) * np.sin(decl)
                + np.cos(phi) * np.cos(decl) * np.cos(angulo_h))
    return np.degrees(np.arcsin(sen_elev))


def checar_intervalos(df, freq='30min'):
    """Confere se a serie e regular (de 30 em 30 min) e lista as lacunas."""
    passos = df.index.to_series().diff().dropna()
    esperado = pd.Timedelta(freq)
    lacunas = passos[passos != esperado]
    duplicados = df.index.duplicated().sum()
    n_esperado = int((df.index[-1] - df.index[0]) / esperado) + 1
    return {
        'n_registros': len(df),
        'n_esperado': n_esperado,
        'faltando': n_esperado - len(df),
        'duplicados': int(duplicados),
        'lacunas': lacunas,     # Series: horario -> tamanho do salto
    }


def resumo_fluxos(df, fluxos, unidades):
    """Tabela resumo (n validos, NaN, estatisticas) de cada fluxo."""
    linhas = []
    for var in fluxos:
        s = df[var]
        linhas.append({
            'variavel': var,
            'unidade': unidades[var],
            'n_validos': s.notna().sum(),
            'n_NaN': s.isna().sum(),
            'min': s.min(),
            'p05': s.quantile(0.05),
            'p25': s.quantile(0.25),
            'mediana': s.median(),
            'media': s.mean(),
            'p75': s.quantile(0.75),
            'p95': s.quantile(0.95),
            'max': s.max(),
        })
    return pd.DataFrame(linhas).set_index('variavel')


def remover_por_flag(df, fluxos, flags_removidas=(2,)):
    """
    Controle de qualidade pela flag do EddyPro: cada fluxo vira NaN nos
    registros em que a SUA flag (qc_H para H, qc_LE para LE, ...) esta em
    `flags_removidas`. As outras colunas e as linhas sao mantidas, para a
    serie continuar regular de 30 em 30 min.

    Retorna o DataFrame filtrado e uma tabela com quantos valores sairam.
    """
    df_qc = df.copy()
    linhas = []
    for var, qc in fluxos.items():
        remover = df[qc].isin(flags_removidas) & df[var].notna()
        df_qc.loc[remover, var] = float('nan')
        linhas.append({'variavel': var,
                       'n_antes': int(df[var].notna().sum()),
                       'removidos': int(remover.sum()),
                       'n_depois': int(df_qc[var].notna().sum()),
                       'removidos_%': 100 * remover.sum() / df[var].notna().sum()})
    return df_qc, pd.DataFrame(linhas).set_index('variavel')


def contar_flags(df, fluxos):
    """Quantidade de registros em cada flag de qualidade (0, 1, 2) por fluxo."""
    tabela = {var: df[qc].value_counts(dropna=False).sort_index()
              for var, qc in fluxos.items()}
    tabela = pd.DataFrame(tabela).fillna(0).astype(int)
    tabela.index.name = 'flag'
    return tabela


# ---------------------------------------------------------------------------
# Graficos
# ---------------------------------------------------------------------------

def _intervalos_noturnos(df):
    """Lista de (inicio, fim) dos blocos consecutivos de noite (dia == 0).
    Como o horario do EddyPro e o FIM do intervalo, cada registro cobre
    (horario - 30 min, horario]."""
    meia_hora = pd.Timedelta('30min')
    noite = df['dia'] == 0
    blocos, inicio, anterior = [], None, None
    for t, e_noite in noite.items():
        if e_noite and inicio is None:
            inicio = t - meia_hora
        if not e_noite and inicio is not None:
            blocos.append((inicio, anterior))
            inicio = None
        anterior = t
    if inicio is not None:
        blocos.append((inicio, anterior))
    return blocos


def _texto_valor(v):
    """Formata o valor escrito ao lado de um ponto fora da escala."""
    return f'{v:.0f}' if abs(v) >= 100 else f'{v:.2f}'


def _grupos_fora(serie, lado, janela='3h'):
    """Agrupa pontos fora da escala (do mesmo lado) proximos no tempo,
    para escrever os valores juntos e evitar textos sobrepostos."""
    grupos, atual = [], []
    for t, v in serie.items():
        if atual and t - atual[-1][0] > pd.Timedelta(janela):
            grupos.append(atual)
            atual = []
        atual.append((t, v))
    if atual:
        grupos.append(atual)
    return grupos


def plot_serie_flags(df, fluxos, rotulos, cores_flag, nomes_flag,
                     titulo, arquivo=None, limites=None):
    """
    Graficos 1 e 2 da etapa 2.2: serie temporal de cada fluxo (um painel por
    variavel), sem filtro, com os pontos coloridos pela flag de qualidade
    do EddyPro e as noites sombreadas.

    limites : None -> grafico 1, escala completa.
              dict {var: (min, max)} -> grafico 2, escala limitada; os pontos
              fora da faixa aparecem como triangulos na borda, com o valor
              real escrito ao lado.
    """
    import numpy as np
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D

    plt.rcParams.update({'font.size': 11, 'axes.labelsize': 11,
                         'axes.titlesize': 12, 'xtick.labelsize': 10,
                         'ytick.labelsize': 10, 'legend.fontsize': 10,
                         'axes.spines.top': False, 'axes.spines.right': False})

    noites = _intervalos_noturnos(df)
    fig, eixos = plt.subplots(len(fluxos), 1, figsize=(11, 8.5), sharex=True)

    for ax, (var, qc) in zip(eixos, fluxos.items()):
        y = df[var]
        if limites is not None:
            ymin, ymax = limites[var]
            y_plot = y.clip(ymin, ymax)
            acima, abaixo = y > ymax, y < ymin
        else:
            y_plot = y
            acima = abaixo = pd.Series(False, index=y.index)
        dentro = ~(acima | abaixo)

        for ini, fim in noites:
            ax.axvspan(ini, fim, color='0.92', lw=0, zorder=0)
        ax.axhline(0, color='0.5', lw=0.8, zorder=1)
        ax.plot(df.index, y_plot, color='0.6', lw=0.7, zorder=2)

        for flag, cor in cores_flag.items():
            sel = (df[qc] == flag) & dentro
            ax.scatter(df.index[sel], y[sel], s=16, color=cor,
                       edgecolor='white', linewidth=0.3, zorder=3)
            for mascara, marcador in ((acima, '^'), (abaixo, 'v')):
                sel = (df[qc] == flag) & mascara
                ax.scatter(df.index[sel], y_plot[sel], s=55, marker=marcador,
                           color=cor, edgecolor='black', linewidth=0.5,
                           zorder=4, clip_on=False)

        if limites is not None:
            ax.set_ylim(ymin, ymax)
            for mascara, lado in ((acima, 'top'), (abaixo, 'bottom')):
                for grupo in _grupos_fora(y[mascara], lado):
                    t0 = grupo[0][0]
                    # valores na ordem do tempo, em uma linha so, junto da borda
                    texto = ', '.join(_texto_valor(v) for _, v in grupo)
                    ax.annotate(texto, (t0, ymax if lado == 'top' else ymin),
                                xytext=(-7, -3 if lado == 'top' else 3),
                                textcoords='offset points', ha='right',
                                va='top' if lado == 'top' else 'bottom',
                                fontsize=9, color='0.1', zorder=5,
                                bbox=dict(boxstyle='round,pad=0.15', fc='white',
                                          ec='none', alpha=0.85))
        else:
            ax.margins(y=0.05)
        ax.margins(x=0.01)
        ax.set_ylabel(rotulos[var])

    eixos[-1].set_xlabel('Local time (UTC$-$4)')
    eixos[-1].xaxis.set_major_locator(mdates.DayLocator(tz=df.index.tz))
    eixos[-1].xaxis.set_minor_locator(
        mdates.HourLocator(byhour=[6, 12, 18], tz=df.index.tz))
    eixos[-1].xaxis.set_major_formatter(
        mdates.DateFormatter('%b %d', tz=df.index.tz))

    legenda = [Line2D([], [], ls='', marker='o', ms=6, color=c,
                      label=nomes_flag[f]) for f, c in cores_flag.items()]
    if limites is not None:
        legenda.append(Line2D([], [], ls='', marker='^', ms=7, color='0.7',
                              markeredgecolor='black', markeredgewidth=0.5,
                              label='Off scale (true value written)'))
    legenda.append(Patch(color='0.92', label='Night'))
    fig.legend(handles=legenda, loc='upper center', ncol=len(legenda),
               frameon=False, bbox_to_anchor=(0.5, 0.955),
               columnspacing=1.2, handletextpad=0.3)
    fig.suptitle(titulo, x=0.5, y=0.99, fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.93))

    if arquivo is not None:
        fig.savefig(arquivo, dpi=300, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


def hora_do_intervalo(df):
    """Hora local (0-23) a que pertence cada intervalo de 30 min.
    O EddyPro marca o FIM do intervalo, entao usamos o centro dele
    (horario - 15 min): 10:30 -> 10 h, 11:00 -> 10 h, 11:30 -> 11 h."""
    return (df.index - pd.Timedelta('15min')).hour


def plot_boxplot_horario(df, fluxos, rotulos, cores_flag, nomes_flag,
                         titulo, arquivo=None, limites=None, semente=1,
                         cor_por='flag', cores_dias=None):
    """
    Grafico 3 da etapa 2.2: um boxplot por hora local do dia (todos os dias
    juntos, SEM filtro), com os valores individuais sobrepostos e coloridos
    pela flag (cor_por='flag') ou pelo dia (cor_por='dia', usando
    cores_dias). Com `limites`, a escala e limitada como no grafico 2 e os
    valores fora dela aparecem como triangulos na borda, com o valor escrito.
    """
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D

    plt.rcParams.update({'font.size': 11, 'axes.labelsize': 11,
                         'axes.titlesize': 12, 'xtick.labelsize': 10,
                         'ytick.labelsize': 10, 'legend.fontsize': 10,
                         'axes.spines.top': False, 'axes.spines.right': False})

    hora = hora_do_intervalo(df)
    horas = np.arange(24)

    # categoria que define a cor de cada ponto
    if cor_por == 'flag':
        categorias = {var: df[qc] for var, qc in fluxos.items()}
        cores = dict(cores_flag)
        nomes = dict(nomes_flag)
    elif cor_por == 'dia':
        dia = pd.Series((df.index - pd.Timedelta('15min')).normalize(),
                        index=df.index)
        dias = sorted(dia.unique())
        cores = {d: cores_dias[i % len(cores_dias)] for i, d in enumerate(dias)}
        nomes = {d: pd.Timestamp(d).strftime('%b %d') for d in dias}
        categorias = {var: dia for var in fluxos}
    else:
        raise ValueError("cor_por deve ser 'flag' ou 'dia'")
    rng = np.random.default_rng(semente)
    jitter = pd.Series(rng.uniform(-0.22, 0.22, len(df)), index=df.index)
    x = hora + jitter.values

    # horas em que a maioria dos intervalos e noturna (para sombrear)
    noite = df['dia'].eq(0).groupby(hora).mean().reindex(horas) > 0.5
    n_por_hora = df.groupby(hora).size().reindex(horas, fill_value=0)

    fig, eixos = plt.subplots(len(fluxos), 1, figsize=(11, 8.5), sharex=True)

    for ax, (var, qc) in zip(eixos, fluxos.items()):
        y = df[var]
        for h in horas[noite.values]:
            ax.axvspan(h - 0.5, h + 0.5, color='0.92', lw=0, zorder=0)
        ax.axhline(0, color='0.5', lw=0.8, zorder=1)

        dados = [y[(hora == h) & y.notna()].values for h in horas]
        ax.boxplot(dados, positions=horas, widths=0.6, whis=1.5,
                   showfliers=False, patch_artist=True, zorder=2,
                   boxprops=dict(facecolor='none', edgecolor='0.25', lw=1),
                   medianprops=dict(color='black', lw=1.8),
                   whiskerprops=dict(color='0.25', lw=1),
                   capprops=dict(color='0.25', lw=1))

        if limites is not None:
            ymin, ymax = limites[var]
            acima, abaixo = y > ymax, y < ymin
        else:
            acima = abaixo = pd.Series(False, index=y.index)
        dentro = ~(acima | abaixo)

        cat = categorias[var]
        for c, cor in cores.items():
            sel = ((cat == c) & dentro).values
            ax.scatter(x[sel], y[sel], s=14, color=cor, alpha=0.85,
                       edgecolor='white', linewidth=0.3, zorder=3)

        if limites is not None:
            ax.set_ylim(ymin, ymax)
            for mascara, lado in ((acima, 'top'), (abaixo, 'bottom')):
                borda = ymax if lado == 'top' else ymin
                for c, cor in cores.items():
                    sel = ((cat == c) & mascara).values
                    ax.scatter(x[sel], np.full(sel.sum(), borda), s=50,
                               marker='^' if lado == 'top' else 'v',
                               color=cor, edgecolor='black', linewidth=0.5,
                               zorder=4, clip_on=False)
                # valores escritos, empilhados, centrados na hora
                fora = y[mascara]
                for h, grupo in fora.groupby(hora[mascara.values]):
                    texto = '\n'.join(_texto_valor(v) for v in grupo)
                    ax.annotate(texto, (h, borda),
                                xytext=(0, -9 if lado == 'top' else 9),
                                textcoords='offset points', ha='center',
                                va='top' if lado == 'top' else 'bottom',
                                fontsize=8.5, color='0.1', zorder=5,
                                linespacing=1.0,
                                bbox=dict(boxstyle='round,pad=0.15',
                                          fc='white', ec='none', alpha=0.85))
        else:
            ax.margins(y=0.05)
        ax.set_ylabel(rotulos[var])

    eixos[-1].set_xlim(-0.6, 23.6)
    eixos[-1].set_xticks(horas[::3])
    eixos[-1].set_xticks(horas, minor=True)
    eixos[-1].set_xticklabels([f'{h:02d}:00' for h in horas[::3]])
    eixos[-1].set_xlabel('Hour of day, local time (UTC$-$4)')

    legenda = [Line2D([], [], ls='', marker='o', ms=6, color=cor,
                      label=nomes[c]) for c, cor in cores.items()]
    if limites is not None:
        legenda.append(Line2D([], [], ls='', marker='^', ms=7, color='0.7',
                              markeredgecolor='black', markeredgewidth=0.5,
                              label='Off scale (true value written)'))
    legenda.append(Patch(color='0.92', label='Night'))
    fig.legend(handles=legenda, loc='upper center', ncol=len(legenda),
               frameon=False, bbox_to_anchor=(0.5, 0.955),
               columnspacing=1.0, handletextpad=0.25)
    fig.suptitle(titulo, x=0.5, y=0.99, fontsize=13)
    fig.text(0.5, 0.005,
             f'Boxes: median, quartiles and whiskers (1.5 IQR) of all half-hours, '
             f'no filter; {n_por_hora.min()}-{n_por_hora.max()} half-hours per '
             f'hour ({df.index.normalize().nunique()} calendar days).',
             ha='center', va='bottom', fontsize=9, color='0.3')
    fig.tight_layout(rect=(0, 0.03, 1, 0.93))

    if arquivo is not None:
        fig.savefig(arquivo, dpi=300, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


def plot_serie_linhas(df, fluxos, rotulos, cores_linha, titulo,
                      arquivo=None, limites=None, sombrear_noite=True,
                      ligar_falhas=False):
    """
    Grafico da etapa 2.5: serie temporal com uma linha continua por fluxo,
    no estilo das figuras dos dados brutos (caixa fechada, grade, titulo em
    negrito). Os valores removidos no controle de qualidade (NaN) aparecem
    como falhas (espacos em branco) na linha; um valor valido isolado entre
    duas falhas vira um ponto pequeno. ligar_falhas=True liga a linha por
    cima das falhas. Com `limites`, valores fora da faixa viram um
    triangulo na borda com o valor real escrito.
    """
    import numpy as np
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates

    plt.rcParams.update(plt.rcParamsDefault)
    plt.rcParams.update({'font.size': 11, 'axes.labelsize': 11,
                         'xtick.labelsize': 10, 'ytick.labelsize': 10})

    noites = _intervalos_noturnos(df) if sombrear_noite else []
    fig, eixos = plt.subplots(len(fluxos), 1, figsize=(16, 9), sharex=True)

    for ax, var in zip(eixos, fluxos):
        y = df[var]
        cor = cores_linha[var]
        if limites is not None:
            ymin, ymax = limites[var]
            y_plot = y.clip(ymin, ymax)
        else:
            y_plot = y

        for ini, fim in noites:
            ax.axvspan(ini, fim, color='0.93', lw=0, zorder=0)
        ax.axhline(0, color='0.4', lw=0.8, zorder=1)
        y_linha = y_plot.dropna() if ligar_falhas else y_plot
        ax.plot(y_linha.index, y_linha, color=cor, lw=1.2, zorder=3)
        if not ligar_falhas:
            # valor valido isolado entre duas falhas nao forma linha:
            # desenha um ponto pequeno para ele nao sumir do grafico
            isolado = (y_plot.notna() & y_plot.shift(1).isna()
                       & y_plot.shift(-1).isna())
            ax.scatter(y_plot.index[isolado], y_plot[isolado], s=8,
                       color=cor, zorder=3, clip_on=False)
        ax.grid(True, alpha=0.3, zorder=0)
        ax.set_ylabel(rotulos[var])

        if limites is not None:
            ax.set_ylim(ymin, ymax)
            for mascara, borda, marcador, lado in ((y > ymax, ymax, '^', 'top'),
                                                   (y < ymin, ymin, 'v', 'bottom')):
                if not mascara.any():
                    continue
                ax.scatter(df.index[mascara], np.full(mascara.sum(), borda),
                           marker=marcador, s=60, color=cor, edgecolor='black',
                           linewidth=0.6, zorder=4, clip_on=False)
                for t, v in y[mascara].items():
                    ax.annotate(f'{_texto_valor(v)} (off scale)', (t, borda),
                                xytext=(-8, -3 if lado == 'top' else 3),
                                textcoords='offset points', ha='right',
                                va='top' if lado == 'top' else 'bottom',
                                fontsize=9, zorder=5,
                                bbox=dict(boxstyle='round,pad=0.15',
                                          fc='white', ec='none', alpha=0.85))
        else:
            ax.margins(y=0.05)
        ax.margins(x=0.01)

    eixos[-1].set_xlabel('Local time (UTC$-$4)')
    eixos[-1].xaxis.set_major_locator(mdates.DayLocator(tz=df.index.tz))
    eixos[-1].xaxis.set_major_formatter(
        mdates.DateFormatter('%Y-%m-%d', tz=df.index.tz))
    fig.suptitle(titulo, fontsize=18, fontweight='bold')
    fig.tight_layout()

    if arquivo is not None:
        fig.savefig(arquivo, dpi=300, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


# ---------------------------------------------------------------------------
# Ciclo diario
# ---------------------------------------------------------------------------

def ciclo_diario(df, fluxos):
    """
    Ciclo diario medio em resolucao de 30 min, juntando todos os dias.

    Cada registro entra no horario de INICIO do seu intervalo (o EddyPro
    marca o fim): o registro das 10:30 cobre 10:00-10:30 e vai para 10:00.
    Assim os horarios vao de 00:00 a 23:30 (48 linhas).

    Retorna uma tabela com, para cada fluxo: mediana, p25, p75, media,
    desvio padrao (dp) e n (numero de valores validos naquele horario).
    """
    inicio = df.index - pd.Timedelta('30min')
    horario = inicio.strftime('%H:%M')
    todos = [f'{h:02d}:{m:02d}' for h in range(24) for m in (0, 30)]

    partes = {}
    for var in fluxos:
        g = df[var].groupby(horario)
        partes[var] = pd.DataFrame({
            'mediana': g.median(),
            'p25': g.quantile(0.25),
            'p75': g.quantile(0.75),
            'media': g.mean(),
            'dp': g.std(),          # desvio padrao (NaN se n < 2)
            'n': g.count(),
        }).reindex(todos)
        partes[var]['n'] = partes[var]['n'].fillna(0).astype(int)

    tabela = pd.concat(partes, axis=1)
    tabela.index.name = 'horario_inicio'
    # fracao noturna de cada horario (para sombrear a noite no grafico)
    tabela[('noite', 'fracao')] = (df['dia'].eq(0).groupby(horario).mean()
                                   .reindex(todos))
    return tabela


def plot_ciclo_diario(tabela, fluxos, rotulos, cores_linha, titulo,
                      arquivo=None, estatistica='mediana', faixa=('p25', 'p75'),
                      limites=None, destaque=None):
    """
    Grafico do ciclo diario: linha da `estatistica` de cada fluxo e uma faixa
    sombreada na mesma cor, no estilo do grafico final da serie (2.5). Cada
    ponto fica no centro do seu intervalo de 30 min (00:15, ..., 23:45).

    estatistica : 'mediana' (padrao) ou 'media'
    faixa       : ('p25', 'p75') -> percentis 25 e 75 (padrao)
                  'dp'           -> estatistica +/- 1 desvio padrao
    limites     : dict {var: (min, max)} so para os fluxos que precisarem;
                  a linha fora da faixa vira um triangulo na borda com o
                  valor escrito, e a faixa sombreada e cortada na borda.
    destaque    : lista de (horario_inicio, texto); marca o horario com uma
                  faixa vertical nos paineis e escreve o texto no primeiro.
    """
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D

    plt.rcParams.update(plt.rcParamsDefault)
    plt.rcParams.update({'font.size': 11, 'axes.labelsize': 11,
                         'xtick.labelsize': 10, 'ytick.labelsize': 10,
                         'legend.fontsize': 10})

    # horario (em horas decimais) do centro de cada intervalo
    h = np.array([int(t[:2]) + int(t[3:]) / 60 for t in tabela.index]) + 0.25
    noite = (tabela[('noite', 'fracao')] > 0.5).values

    fig, eixos = plt.subplots(len(fluxos), 1, figsize=(12, 9), sharex=True)
    for ax, var in zip(eixos, fluxos):
        cor = cores_linha[var]
        t = tabela[var]
        for hc, e_noite in zip(h, noite):
            if e_noite:
                ax.axvspan(hc - 0.25, hc + 0.25, color='0.93', lw=0, zorder=0)
        ax.axhline(0, color='0.4', lw=0.8, zorder=1)
        if faixa == 'dp':
            inf, sup = t[estatistica] - t['dp'], t[estatistica] + t['dp']
        else:
            inf, sup = t[faixa[0]], t[faixa[1]]
        for horario, _ in (destaque or []):
            hd = int(horario[:2]) + int(horario[3:]) / 60 + 0.25
            ax.axvspan(hd - 0.25, hd + 0.25, color='#f2c94c', alpha=0.35,
                       lw=0, zorder=1)
        ax.fill_between(h, inf, sup, color=cor, alpha=0.2, lw=0, zorder=2)
        y = t[estatistica]
        lim = (limites or {}).get(var)
        y_plot = y.clip(*lim) if lim else y
        ax.plot(h, y_plot, color=cor, lw=1.8, marker='o', ms=3.5, zorder=3)
        ax.grid(True, alpha=0.3, zorder=0)
        ax.set_ylabel(rotulos[var])
        if lim:
            ax.set_ylim(*lim)
            nome_curto = {'mediana': 'median', 'media': 'mean'}.get(
                estatistica, estatistica)
            for mascara, borda, marcador, lado in ((y > lim[1], lim[1], '^', 'top'),
                                                   (y < lim[0], lim[0], 'v', 'bottom')):
                sel = mascara.values
                if not sel.any():
                    continue
                ax.scatter(h[sel], np.full(sel.sum(), borda), marker=marcador,
                           s=70, color=cor, edgecolor='black', linewidth=0.6,
                           zorder=5, clip_on=False)
                for hx, v in zip(h[sel], y[mascara]):
                    ax.annotate(f'{_texto_valor(v)} ({nome_curto}, off scale)',
                                (hx, borda), xytext=((-9 if hx > 18 else 9), 4 if lado == 'bottom' else -4),
                                textcoords='offset points',
                                ha=('right' if hx > 18 else 'left'),
                                va='bottom' if lado == 'bottom' else 'top',
                                fontsize=9, zorder=6,
                                bbox=dict(boxstyle='round,pad=0.15', fc='white',
                                          ec='none', alpha=0.85))
        else:
            ax.margins(y=0.08)

    eixos[-1].set_xlim(0, 24)
    eixos[-1].set_xticks(np.arange(0, 25, 3))
    eixos[-1].set_xticks(np.arange(0, 24.5, 1), minor=True)
    eixos[-1].set_xticklabels([f'{x:02d}:00' for x in range(0, 25, 3)])
    eixos[-1].set_xlabel('Local time (UTC$-$4)')

    if faixa == 'dp':
        nome_faixa = '$\\pm$1 standard deviation'
    else:
        nome_faixa = {('p25', 'p75'): '25th-75th percentile'}.get(
            tuple(faixa), ' - '.join(faixa))
    nome_est = {'mediana': 'Median', 'media': 'Mean'}.get(estatistica, estatistica)
    legenda = [Line2D([], [], color='0.2', lw=1.8, marker='o', ms=3.5,
                      label=nome_est),
               Patch(color='0.2', alpha=0.2, lw=0, label=nome_faixa),
               Patch(color='0.93', label='Night')]
    fig.legend(handles=legenda, loc='upper center', ncol=3, frameon=False,
               bbox_to_anchor=(0.5, 0.955))
    for horario, texto in (destaque or []):
        hd = int(horario[:2]) + int(horario[3:]) / 60 + 0.25
        eixos[0].annotate(texto, (hd + 0.3, 0.96), xycoords=('data', 'axes fraction'),
                          ha='left', va='top', fontsize=9, color='0.15',
                          bbox=dict(boxstyle='round,pad=0.25', fc='#fdf3d0',
                                    ec='#d9b23a', lw=0.6))

    n_min = int(min(tabela[v]['n'].min() for v in fluxos))
    n_max = int(max(tabela[v]['n'].max() for v in fluxos))
    fig.text(0.5, 0.005, f'Half-hourly statistics over all days; '
             f'{n_min}-{n_max} valid values per half-hour.',
             ha='center', va='bottom', fontsize=9, color='0.3')
    fig.suptitle(titulo, fontsize=18, fontweight='bold', y=0.995)
    fig.tight_layout(rect=(0, 0.025, 1, 0.94))

    if arquivo is not None:
        fig.savefig(arquivo, dpi=300, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


# ---------------------------------------------------------------------------
# Salvar tabelas
# ---------------------------------------------------------------------------

def achatar_colunas(tabela, sep='_'):
    """Colunas em dois niveis ('H', 'mediana') -> uma so ('H_mediana'),
    mais facil de abrir no Excel ou no LibreOffice."""
    t = tabela.copy()
    if isinstance(t.columns, pd.MultiIndex):
        t.columns = [sep.join(map(str, c)) for c in t.columns]
    return t


def salvar_csv(tabela, arquivo, casas=4):
    """Salva em CSV (separador ',', decimal '.') e avisa onde ficou."""
    t = tabela.copy()
    numericas = t.select_dtypes('number').columns
    t[numericas] = t[numericas].round(casas)
    t.to_csv(arquivo)
    print('Tabela salva em:', arquivo)



def plot_ciclo_diario_energia(tabela, cores_linha, titulo, arquivo=None,
                              estatistica='mediana', faixa=('p25', 'p75'),
                              limites=None, destaque=None):
    """
    Ciclo diario com H e LE no MESMO painel (mesma escala, W m-2) e o fluxo
    de momento (Tau) no painel de baixo, no estilo de plot_ciclo_diario.

    estatistica : 'mediana' (padrao) ou 'media'
    faixa       : ('p25', 'p75') -> percentis 25 e 75 (padrao)
                  'dp'           -> estatistica +/- 1 desvio padrao
    limites     : dict com 'energia' (painel de H e LE) e/ou 'Tau'; valores
                  da linha fora da faixa viram triangulo na borda com o valor.
    destaque    : lista de (horario_inicio, texto), como em plot_ciclo_diario.
    """
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D

    plt.rcParams.update(plt.rcParamsDefault)
    plt.rcParams.update({'font.size': 11, 'axes.labelsize': 11,
                         'xtick.labelsize': 10, 'ytick.labelsize': 10,
                         'legend.fontsize': 10})

    h = np.array([int(t[:2]) + int(t[3:]) / 60 for t in tabela.index]) + 0.25
    noite = (tabela[('noite', 'fracao')] > 0.5).values
    nomes = {'H': 'Sensible heat flux (H)', 'LE': 'Latent heat flux (LE)',
             'Tau': r'Momentum flux ($\tau$)'}

    fig, (ax_e, ax_t) = plt.subplots(
        2, 1, figsize=(12, 8), sharex=True,
        gridspec_kw={'height_ratios': [1.6, 1]})

    nome_curto = {'mediana': 'median', 'media': 'mean'}.get(estatistica,
                                                             estatistica)
    for ax, variaveis, chave in ((ax_e, ['LE', 'H'], 'energia'),
                                 (ax_t, ['Tau'], 'Tau')):
        for hc, e_noite in zip(h, noite):
            if e_noite:
                ax.axvspan(hc - 0.25, hc + 0.25, color='0.93', lw=0, zorder=0)
        for horario, _ in (destaque or []):
            hd = int(horario[:2]) + int(horario[3:]) / 60 + 0.25
            ax.axvspan(hd - 0.25, hd + 0.25, color='#f2c94c', alpha=0.35,
                       lw=0, zorder=1)
        ax.axhline(0, color='0.4', lw=0.8, zorder=1)
        lim = (limites or {}).get(chave)
        for var in variaveis:
            cor = cores_linha[var]
            t = tabela[var]
            if faixa == 'dp':
                inf, sup = t[estatistica] - t['dp'], t[estatistica] + t['dp']
            else:
                inf, sup = t[faixa[0]], t[faixa[1]]
            ax.fill_between(h, inf, sup, color=cor, alpha=0.2, lw=0, zorder=2)
            y = t[estatistica]
            y_plot = y.clip(*lim) if lim else y
            ax.plot(h, y_plot, color=cor, lw=1.8, marker='o', ms=3.5, zorder=3)
            if lim:
                for mascara, borda, marcador, lado in ((y > lim[1], lim[1], '^', 'top'),
                                                       (y < lim[0], lim[0], 'v', 'bottom')):
                    sel = mascara.values
                    if not sel.any():
                        continue
                    ax.scatter(h[sel], np.full(sel.sum(), borda), marker=marcador,
                               s=70, color=cor, edgecolor='black', linewidth=0.6,
                               zorder=5, clip_on=False)
                    for hx, v in zip(h[sel], y[mascara]):
                        ax.annotate(f'{var}: {_texto_valor(v)} ({nome_curto}, off scale)',
                                    (hx, borda),
                                    xytext=((-9 if hx > 18 else 9), 4 if lado == 'bottom' else -4),
                                    textcoords='offset points',
                                    ha=('right' if hx > 18 else 'left'),
                                    va='bottom' if lado == 'bottom' else 'top',
                                    fontsize=9, zorder=6,
                                    bbox=dict(boxstyle='round,pad=0.15',
                                              fc='white', ec='none', alpha=0.85))
        ax.grid(True, alpha=0.3, zorder=0)
        if lim:
            ax.set_ylim(*lim)
        else:
            ax.margins(y=0.08)

    for horario, texto in (destaque or []):
        hd = int(horario[:2]) + int(horario[3:]) / 60 + 0.25
        ax_e.annotate(texto, (hd + 0.3, 0.96), xycoords=('data', 'axes fraction'),
                      ha='left', va='top', fontsize=9, color='0.15',
                      bbox=dict(boxstyle='round,pad=0.25', fc='#fdf3d0',
                                ec='#d9b23a', lw=0.6))

    ax_e.set_ylabel('Energy flux (W m$^{-2}$)')
    ax_t.set_ylabel('Momentum flux\n' r'$\tau$ (kg m$^{-1}$ s$^{-2}$)')

    ax_t.set_xlim(0, 24)
    ax_t.set_xticks(np.arange(0, 25, 3))
    ax_t.set_xticks(np.arange(0, 24.5, 1), minor=True)
    ax_t.set_xticklabels([f'{x:02d}:00' for x in range(0, 25, 3)])
    ax_t.set_xlabel('Local time (UTC$-$4)')

    legenda = [Line2D([], [], color=cores_linha[v], lw=1.8, marker='o', ms=3.5,
                      label=nomes[v]) for v in ('H', 'LE', 'Tau')]
    nome_faixa = ('$\\pm$1 standard deviation' if faixa == 'dp'
                  else '25th-75th percentile')
    legenda += [Patch(color='0.2', alpha=0.2, lw=0, label=nome_faixa),
                Patch(color='0.93', label='Night')]
    fig.legend(handles=legenda, loc='upper center', ncol=5, frameon=False,
               bbox_to_anchor=(0.5, 0.95), columnspacing=1.2,
               handletextpad=0.4)

    n_min = int(min(tabela[v]['n'].min() for v in ('H', 'LE', 'Tau')))
    n_max = int(max(tabela[v]['n'].max() for v in ('H', 'LE', 'Tau')))
    nome_est = {'mediana': 'median', 'media': 'mean'}.get(estatistica, estatistica)
    fig.text(0.5, 0.005, f'Lines: {nome_est} of each half-hour over all days; '
             f'{n_min}-{n_max} valid values per half-hour.',
             ha='center', va='bottom', fontsize=9, color='0.3')
    fig.suptitle(titulo, fontsize=18, fontweight='bold', y=0.995)
    fig.tight_layout(rect=(0, 0.025, 1, 0.92))

    if arquivo is not None:
        fig.savefig(arquivo, dpi=300, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig


# ---------------------------------------------------------------------------
# Comparacao CHUVOSO x SECO (etapa 4)
# ---------------------------------------------------------------------------

def ler_ciclo_csv(arquivo):
    """Le a tabela 03_ciclo_diario_30min.csv e volta as colunas para dois
    niveis: 'H_media' -> ('H', 'media'), 'noite_fracao' -> ('noite', 'fracao')."""
    t = pd.read_csv(arquivo, index_col=0)
    t.columns = pd.MultiIndex.from_tuples([tuple(c.split('_', 1)) for c in t.columns])
    return t


def _painel_ciclo(ax, tabela, variaveis, cores_linha, estatistica='media',
                  faixa='dp', lim=None, destaque=None, rotulo_var=False,
                  texto_curto=False):
    """Desenha um painel de ciclo diario (uma ou mais variaveis) em `ax`.
    Mesmo estilo de plot_ciclo_diario. Retorna nada.
    texto_curto: escreve so o valor junto do triangulo (paineis estreitos)."""
    import numpy as np

    h = np.array([int(t[:2]) + int(t[3:]) / 60 for t in tabela.index]) + 0.25
    noite = (tabela[('noite', 'fracao')] > 0.5).values
    nome_curto = {'mediana': 'median', 'media': 'mean'}.get(estatistica, estatistica)

    for hc, e_noite in zip(h, noite):
        if e_noite:
            ax.axvspan(hc - 0.25, hc + 0.25, color='0.93', lw=0, zorder=0)
    for horario, _ in (destaque or []):
        hd = int(horario[:2]) + int(horario[3:]) / 60 + 0.25
        ax.axvspan(hd - 0.25, hd + 0.25, color='#f2c94c', alpha=0.35, lw=0,
                   zorder=1)
    ax.axhline(0, color='0.4', lw=0.8, zorder=1)

    for var in variaveis:
        cor = cores_linha[var]
        t = tabela[var]
        if faixa == 'dp':
            inf, sup = t[estatistica] - t['dp'], t[estatistica] + t['dp']
        else:
            inf, sup = t[faixa[0]], t[faixa[1]]
        ax.fill_between(h, inf, sup, color=cor, alpha=0.2, lw=0, zorder=2)
        y = t[estatistica]
        y_plot = y.clip(*lim) if lim else y
        ax.plot(h, y_plot, color=cor, lw=1.8, marker='o', ms=3, zorder=3)
        if lim:
            for mascara, borda, marcador, lado in ((y > lim[1], lim[1], '^', 'top'),
                                                   (y < lim[0], lim[0], 'v', 'bottom')):
                sel = mascara.values
                if not sel.any():
                    continue
                ax.scatter(h[sel], np.full(sel.sum(), borda), marker=marcador,
                           s=60, color=cor, edgecolor='black', linewidth=0.6,
                           zorder=5, clip_on=False)
                for hx, v in zip(h[sel], y[mascara]):
                    txt = (f'{var}: ' if rotulo_var else '') + (
                        _texto_valor(v) if texto_curto
                        else f'{_texto_valor(v)} ({nome_curto}, off scale)')
                    ax.annotate(txt, (hx, borda),
                                xytext=((-8 if hx > 18 else 8), 4 if lado == 'bottom' else -4),
                                textcoords='offset points',
                                ha=('right' if hx > 18 else 'left'),
                                va='bottom' if lado == 'bottom' else 'top',
                                fontsize=8.5, zorder=6,
                                bbox=dict(boxstyle='round,pad=0.15', fc='white',
                                          ec='none', alpha=0.85))
    if lim:
        ax.set_ylim(*lim)
    ax.grid(True, alpha=0.3, zorder=0)


def _eixo_x_horas(ax, rotular_24=True):
    import numpy as np
    ax.set_xlim(0, 24)
    ax.set_xticks(np.arange(0, 25, 3))
    ax.set_xticks(np.arange(0, 24.5, 1), minor=True)
    rotulos = [f'{x:02d}:00' for x in range(0, 25, 3)]
    if not rotular_24:          # evita '24:00' encostar no '00:00' ao lado
        rotulos[-1] = ''
    ax.set_xticklabels(rotulos)
    ax.set_xlabel('Local time (UTC$-$4)')


def plot_comparacao_ciclo(tabelas, titulos, cores_linha, rotulos, titulo,
                          arquivo=None, versao='3paineis', estatistica='media',
                          faixa='dp', limites=None, destaques=None):
    """
    Ciclos diarios dos periodos lado a lado (uma coluna por periodo), sem
    sobrepor, com a MESMA escala em cada linha de paineis.

    tabelas   : dict {periodo: tabela do ciclo diario}, na ordem das colunas
    titulos   : dict {periodo: titulo da coluna}
    versao    : '3paineis' -> linhas H, LE, Tau
                'energia'  -> linhas (H + LE) e Tau
    limites   : dict {chave: (min, max)}; chaves 'H', 'LE', 'Tau' (3paineis)
                ou 'energia', 'Tau' (energia). Sem chave -> escala automatica,
                igual nas colunas.
    destaques : dict {periodo: [(horario, texto), ...]}
    """
    import numpy as np
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D

    plt.rcParams.update(plt.rcParamsDefault)
    plt.rcParams.update({'font.size': 11, 'axes.labelsize': 11,
                         'xtick.labelsize': 10, 'ytick.labelsize': 10,
                         'legend.fontsize': 10})

    if versao == '3paineis':
        linhas = [(['H'], 'H', rotulos['H']), (['LE'], 'LE', rotulos['LE']),
                  (['Tau'], 'Tau', rotulos['Tau'])]
        alturas, tamanho = [1, 1, 1], (15, 10)
    else:
        linhas = [(['LE', 'H'], 'energia', 'Energy flux (W m$^{-2}$)'),
                  (['Tau'], 'Tau', rotulos['Tau'])]
        alturas, tamanho = [1.6, 1], (15, 8.5)

    periodos = list(tabelas)
    fig, eixos = plt.subplots(len(linhas), len(periodos), figsize=tamanho,
                              sharex='col', sharey='row', squeeze=False,
                              gridspec_kw={'height_ratios': alturas,
                                           'wspace': 0.06})

    for j, per in enumerate(periodos):
        for i, (variaveis, chave, rotulo) in enumerate(linhas):
            ax = eixos[i, j]
            _painel_ciclo(ax, tabelas[per], variaveis, cores_linha,
                          estatistica, faixa, (limites or {}).get(chave),
                          (destaques or {}).get(per),
                          rotulo_var=(len(variaveis) > 1),
                          texto_curto=(len(periodos) >= 3))
            if j == 0:
                ax.set_ylabel(rotulo)
        eixos[0, j].set_title(titulos[per], fontsize=13, loc='left')
        for horario, texto in (destaques or {}).get(per, []):
            hd = int(horario[:2]) + int(horario[3:]) / 60 + 0.25
            eixos[0, j].annotate(texto, (hd + 0.3, 0.96),
                                 xycoords=('data', 'axes fraction'),
                                 ha='left', va='top', fontsize=9, color='0.15',
                                 bbox=dict(boxstyle='round,pad=0.25',
                                           fc='#fdf3d0', ec='#d9b23a', lw=0.6))
        _eixo_x_horas(eixos[-1, j], rotular_24=(j == len(periodos) - 1))

    # escala automatica (sem limite) igual nas colunas, com folga
    for i, (variaveis, chave, _) in enumerate(linhas):
        if not (limites or {}).get(chave):
            eixos[i, 0].margins(y=0.08)
            eixos[i, 0].autoscale(axis='y')

    nome_est = {'mediana': 'Median', 'media': 'Mean'}.get(estatistica, estatistica)
    nome_faixa = ('$\\pm$1 standard deviation' if faixa == 'dp'
                  else '25th-75th percentile')
    if versao == '3paineis':
        legenda = [Line2D([], [], color='0.2', lw=1.8, marker='o', ms=3,
                          label=nome_est)]
    else:
        nomes = {'H': 'Sensible heat flux (H)', 'LE': 'Latent heat flux (LE)',
                 'Tau': r'Momentum flux ($\tau$)'}
        legenda = [Line2D([], [], color=cores_linha[v], lw=1.8, marker='o',
                          ms=3, label=nomes[v]) for v in ('H', 'LE', 'Tau')]
    legenda += [Patch(color='0.2', alpha=0.2, lw=0, label=nome_faixa),
                Patch(color='0.93', label='Night')]
    fig.legend(handles=legenda, loc='upper center', ncol=len(legenda),
               frameon=False, bbox_to_anchor=(0.5, 0.955))

    textos_n = []
    for per in periodos:
        t = tabelas[per]
        vs = [v for v in ('H', 'LE', 'Tau') if v in t.columns.get_level_values(0)]
        textos_n.append(f'{titulos[per].split(" (")[0]}: '
                        f'{int(min(t[v]["n"].min() for v in vs))}-'
                        f'{int(max(t[v]["n"].max() for v in vs))}')
    nota_fora = ('; triangles: off-scale value (written beside)'
                 if len(periodos) >= 3 and limites else '')
    fig.text(0.5, 0.005, f'{nome_est} of each half-hour over all days; valid '
             f'values per half-hour - ' + '; '.join(textos_n) + nota_fora + '.',
             ha='center', va='bottom', fontsize=9, color='0.3')
    fig.suptitle(titulo, fontsize=18, fontweight='bold', y=0.995)
    fig.tight_layout(rect=(0, 0.025, 1, 0.93))

    if arquivo is not None:
        fig.savefig(arquivo, dpi=300, bbox_inches='tight')
        print('Figura salva em:', arquivo)
    return fig
