# -*- coding: utf-8 -*-
"""
Configuracoes gerais da atividade de micrometeorologia (Campina).

Todos os caminhos sao relativos a raiz do repositorio (EDDYPRO_AULA_MICRO),
entao os scripts funcionam em qualquer computador sem precisar editar nada.
"""

from pathlib import Path


#%% Raiz do repositorio

def _achar_raiz():
    """Procura, subindo as pastas, a que contem 07_RESULTADOS_EDDYPRO."""
    try:
        inicio = Path(__file__).resolve().parent
    except NameError:  # rodando celula solta no console
        inicio = Path.cwd().resolve()
    for pasta in [inicio, *inicio.parents]:
        if (pasta / '07_RESULTADOS_EDDYPRO').is_dir():
            return pasta
    raise FileNotFoundError(
        'Nao encontrei a pasta 07_RESULTADOS_EDDYPRO. '
        'Rode o script de dentro do repositorio EDDYPRO_AULA_MICRO.')


RAIZ = _achar_raiz()

#%% Local da torre (do arquivo .metadata do EddyPro)

LATITUDE = -2.180871725
LONGITUDE = -59.02231216

#%% Fuso horario

# Os arquivos .ghg/.asc estao em UTC, entao o EddyPro tambem sai em UTC.
FUSO_ORIGEM = 'UTC'
FUSO_LOCAL = 'America/Manaus'      # UTC-04:00, sem horario de verao

#%% Entradas: saidas do EddyPro (full_output, medias de 30 min)

PASTA_EDDYPRO = RAIZ / '07_RESULTADOS_EDDYPRO'

FULL_OUTPUT = {
    'CHUVOSO': PASTA_EDDYPRO / 'CHUVOSO' /
        'eddypro_campina_full_output_2026-12-07T102728_adv.csv',
    'SECO': PASTA_EDDYPRO / 'SECO' /
        'eddypro_campina_full_output_2026-12-07T113427_adv.csv',
}

#%% Saidas do Python

PASTA_SAIDA = RAIZ / '08_RESULTADOS_PYTHON' / 'EDDYPRO'


def pasta_saida(periodo, tipo):
    """Ex.: pasta_saida('CHUVOSO', 'figuras') -> .../EDDYPRO/CHUVOSO/figuras
    Cria a pasta se ela ainda nao existir."""
    pasta = PASTA_SAIDA / periodo / tipo
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


#%% Variaveis de interesse (nome da coluna no full_output -> flag de qualidade)

FLUXOS = {
    'H':   'qc_H',     # calor sensivel  [W m-2]
    'LE':  'qc_LE',    # calor latente   [W m-2]
    'Tau': 'qc_Tau',   # fluxo de momento [kg m-1 s-2]
}

# Rotulos dos graficos (em ingles)
ROTULOS = {
    'H':   'Sensible heat flux\nH (W m$^{-2}$)',
    'LE':  'Latent heat flux\nLE (W m$^{-2}$)',
    'Tau': 'Momentum flux\n' r'$\tau$ (kg m$^{-1}$ s$^{-2}$)',
}

NOME_PERIODO = {'CHUVOSO': 'Wet season', 'SECO': 'Dry season'}

# Cores das flags de qualidade (seguras para daltonismo)
CORES_FLAG = {0: '#0072B2',   # azul    - melhor qualidade
              1: '#E69F00',   # laranja - intermediaria
              2: '#D55E00'}   # vermelho - ruim
NOMES_FLAG = {0: 'Flag 0 (high quality)',
              1: 'Flag 1 (intermediate)',
              2: 'Flag 2 (poor)'}

# Faixa do eixo y no grafico 2 da etapa 2.2 (escala "util", apenas para
# visualizar). NAO e o controle de qualidade: os limites fisicos da 2.3
# serao definidos depois.
LIMITES_ZOOM = {
    'H':   (-150, 450),    # W m-2
    'LE':  (-150, 800),    # W m-2
    'Tau': (-1.0, 0.25),   # kg m-1 s-2
}

# Cores dos dias no grafico 3 (paleta Okabe-Ito, segura para daltonismo)
CORES_DIAS = ['#0072B2', '#E69F00', '#009E73', '#CC79A7', '#8C8C8C',
              '#000000', '#56B4E9', '#D55E00']

# Grafico final da serie temporal (2.5): uma linha continua por fluxo
CORES_LINHA = {'H': 'red', 'LE': '#DAA520', 'Tau': 'blue'}   # vermelho, amarelo, azul

# Escala do grafico final. LE foi ampliado para baixo para mostrar o
# valor negativo de 08/03 08:00 (-237 W m-2). H e Tau continuam com o
# valor desse registro fora da escala (indicado com triangulo e valor).
LIMITES_FINAL = {
    'H':   (-150, 450),
    'LE':  (-300, 800),
    'Tau': (-1.0, 0.25),
}

# Ciclo diario do CHUVOSO com a media (2.6): escala limitada so para H e Tau,
# para o ciclo normal ficar legivel; a falha das 07:30 (registro de 08/03
# 08:00) aparece como triangulo na borda com o valor escrito.
LIMITES_CICLO_CHUVOSO = {
    'H':   (-200, 300),    # W m-2
    'Tau': (-0.7, 0.5),    # kg m-1 s-2
}
# Horario do registro de 08/03 08:00 (flag 1 no EddyPro). Obs.: a intensidade
# de sinal media do LI-7500 nesse intervalo foi 32% (CAMPINA_CHUVOSO_30MIN.csv).
DESTAQUE_CHUVOSO = [('07:30', 'Flag 1')]

# Mesmo tratamento no grafico com H e LE juntos (painel de energia + Tau)
LIMITES_CICLO_ENERGIA_CHUVOSO = {
    'energia': (-200, 700),   # W m-2 (H e LE no mesmo painel)
    'Tau':     (-0.7, 0.5),   # kg m-1 s-2
}

# Etapa 4 - comparacao CHUVOSO x SECO (mesma escala nas duas colunas)
LIMITES_COMPARACAO_3PAINEIS = {
    'H':   (-200, 300),     # W m-2
    'Tau': (-0.7, 0.5),     # kg m-1 s-2   (LE: escala automatica)
}
LIMITES_COMPARACAO_ENERGIA = {
    'energia': (-200, 700), # W m-2 (H e LE no mesmo painel)
    'Tau':     (-0.7, 0.5),
}
TITULO_COLUNA = {'CHUVOSO': 'Wet season (Mar 04-09, 2026)',
                 'SECO': 'Dry season (Jun 22-29, 2026)'}


#%% Etapa 5 em diante - dados brutos de 10 Hz (.asc extraidos dos .ghg)

PASTA_ASC = {
    'CHUVOSO': RAIZ / '02_DADOS_ASC_10HZ' / 'CHUVOSO',
    'SECO':    RAIZ / '02_DADOS_ASC_10HZ' / 'SECO',
}

# Saidas dos dados de 10 Hz (ao lado da pasta EDDYPRO)
PASTA_SAIDA_ASC = RAIZ / '08_RESULTADOS_PYTHON' / 'ASC_10HZ'


# Versao simples (sem controle de qualidade, so -9999 -> NaN e rotacao dupla)
PASTA_SAIDA_ASC_SIMPLES = RAIZ / '08_RESULTADOS_PYTHON' / 'ASC_10HZ_SIMPLES'


def pasta_saida_asc(periodo, tipo, versao='completa'):
    """Ex.: pasta_saida_asc('CHUVOSO', 'figuras') -> .../ASC_10HZ/CHUVOSO/figuras
         pasta_saida_asc('CHUVOSO', 'tabelas', 'simples')
             -> .../ASC_10HZ_SIMPLES/CHUVOSO/tabelas
    Cria a pasta se ela ainda nao existir."""
    raiz = PASTA_SAIDA_ASC_SIMPLES if versao == 'simples' else PASTA_SAIDA_ASC
    pasta = raiz / periodo / tipo
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


#%% Etapa 6 - saida de alta frequencia do EddyPro, Level 7 (10 Hz)
# Um arquivo por meia hora; o nome marca o FIM do intervalo (UTC).
# Ja passou por picos, crosswind, angulo de ataque, rotacao dupla, time lag
# e media em bloco: as colunas sao FLUTUACOES (media ~0).

PASTA_LEVEL7 = {
    'CHUVOSO': PASTA_EDDYPRO / 'CHUVOSO' / 'eddypro_raw_datasets' / 'level_7',
    'SECO':    PASTA_EDDYPRO / 'SECO' / 'eddypro_raw_datasets' / 'level_7',
}

PASTA_SAIDA_LEVEL7 = RAIZ / '08_RESULTADOS_PYTHON' / 'LEVEL7'


def pasta_saida_level7(periodo, tipo):
    """Ex.: pasta_saida_level7('CHUVOSO', 'figuras') -> .../LEVEL7/CHUVOSO/figuras
    Cria a pasta se ela ainda nao existir."""
    pasta = PASTA_SAIDA_LEVEL7 / periodo / tipo
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta
