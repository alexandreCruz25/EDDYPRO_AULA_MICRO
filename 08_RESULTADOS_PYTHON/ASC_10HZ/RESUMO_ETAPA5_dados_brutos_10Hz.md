---
title: "Etapa 5 – Dados brutos de 10 Hz (período chuvoso): resumo, métodos e código"
subtitle: "Atividade de micrometeorologia – Campina (ATTO) – arquivo de exemplo 04/03/2026, 10:00–10:30 (hora local)"
---

# 1. Objetivo e organização

- **Objetivo:** calcular "à mão", a partir dos dados brutos de 10 Hz, os fluxos de **calor sensível (H)**, **calor latente (LE)** e **momento (τ)** pela folha de equações do professor, e comparar com o EddyPro.
- **Dados:** arquivos `.asc` em `02_DADOS_ASC_10HZ/CHUVOSO` (247 arquivos) e `SECO` (347).
    - Cada arquivo tem 30 min de medidas a 10 Hz, ou seja, 18 000 linhas.
    - O horário está em **UTC**, e o nome do arquivo marca o **início** do intervalo.
- **Instrumentos:** anemômetro sônico Gill WindMaster Pro e analisador de gás de caminho aberto LI‑7500DS, a poucos centímetros do sônico, na torre de 28 m.
- **Estratégia:** montar e testar cada etapa num **arquivo de exemplo** (`2026-03-04T140000`, 04/03, 10:00–10:30 local). Depois aplicar a todos os arquivos (5.6), tratando cada meia hora de forma independente, como no artigo de referência.
- **Código:**
    - `scripts/funcoes_asc.py`: as funções;
    - `scripts/04_asc_chuvoso.py`: as células de cada etapa;
    - `scripts/config.py`: caminhos e constantes.
- **Saídas:** `08_RESULTADOS_PYTHON/ASC_10HZ/CHUVOSO/tabelas` (tabelas 01 a 25) e `.../figuras` (figuras 01 a 04).

Os trechos de código abaixo foram **resumidos** para leitura: docstrings e partes de formatação de tabela foram retiradas. A versão completa está em `funcoes_asc.py`.

# 2. Referências

| Referência | Para que usamos |
|---|---|
| **Folha "Fluxos turbulentos – covariância de vórtices"** (professor) | Equações das covariâncias, dos fluxos (H, LE, τ) e das propriedades do ar (ρ, cp, Lv, θ, q) |
| **Sabbatini et al. (2018)**, *Int. Agrophysics* 32: 495–515 | Rotina padrão da rede europeia ICOS (14 passos). De onde tiramos os parâmetros do controle de qualidade e a escolha da rotação. **Referência principal** |
| **Mauder et al. (2013)** (citado no Sabbatini) | Remoção de picos por mediana e MAD |
| **Vickers & Mahrt (1997)** (citado) | Testes clássicos de qualidade do dado de 10 Hz |
| **Wilczak et al. (2001); Aubinet et al. (2000)** (citados) | Rotação de coordenadas (rotação dupla) |
| **Webb, Pearman & Leuning (1980)** (citado) | Correção de densidade (WPL). **Não aplicada** |
| **Schotanus et al. (1983)** (citado) | Correção de umidade na temperatura sônica. **Não aplicada** |
| **Foken & Wichura (1996)** (citado) | Testes de estacionaridade e turbulência (base das flags 0/1/2 do EddyPro). **Não aplicados** |
| **Manual LI‑COR LI‑7500DS** | Decodificação dos códigos de diagnóstico do analisador |
| **Slides "Processamento de dados de fluxo no EddyPro"** (C. S. Farias) | Limites do controle de qualidade usados no projeto EddyPro da Campina |

# 3. Etapa 5.1 – Leitura e checagem de um arquivo

## 5.1a Leitura de todas as colunas

**O que faz.** Lê as 34 colunas do `.asc`, pulando as 7 linhas de cabeçalho do instrumento. Cria duas colunas de horário a partir de `Seconds` (segundos desde 01/01/1970 UTC) e `Nanoseconds` (a fração do segundo). As colunas `Date` e `Time` originais são mantidas.

**Por que assim.** Converter números inteiros para data é rápido e seguro. O texto `14:00:00:100` não segue um formato padrão.

```python
def ler_asc(caminho):
    cabecalho = ler_cabecalho_asc(caminho)                 # 7 linhas do instrumento
    df = pd.read_csv(caminho, sep='\t', skiprows=7,
                     dtype={'Date': str, 'Time': str})
    df = df.drop(columns='DATAH')                          # so marca o tipo da linha

    # instante de cada registro = Seconds + Nanoseconds (UTC)
    tempo = pd.to_datetime(df['Seconds'] * 1_000_000_000 + df['Nanoseconds'],
                           unit='ns', utc=True)
    df['datetime_utc'] = tempo
    df['datetime_local'] = tempo.dt.tz_convert('America/Manaus')   # UTC-4
    return df, cabecalho
```

**Resultado:** 18 000 registros, lidos em 0,07 s. Os 594 arquivos levariam menos de 1 minuto.

## 5.1b Regularidade e horário

**O que faz.** Confere se:
- há 18 000 registros;
- o passo de tempo é sempre 0,1 s;
- o contador `Sequence Number` não tem saltos (um salto indicaria registros perdidos);
- `Date` + `Time` batem com o horário calculado.

```python
passo_t   = tempo.diff().dt.total_seconds().round(6)     # deve ser 0,1 s
passo_seq = df['Sequence Number'].diff()                  # deve ser constante
passo_seq_tipico = passo_seq.mode().iloc[0]               # aqui: 30
saltos = (passo_seq != passo_seq_tipico).sum()

# '14:00:00:100' -> '14:00:00.100' para comparar com o horario calculado
texto = df['Date'] + ' ' + df['Time'].str.replace(r':(\d{3})$', r'.\1', regex=True)
tempo_texto = pd.to_datetime(texto, format='%Y-%m-%d %H:%M:%S.%f', utc=True)
```

**Resultado:**
- O `Sequence Number` não tem saltos, então **nenhum registro foi perdido**.
- O relógio do datalogger deu um pulo de **+2,09 s** às 10:11:40 e voltou **−1,90 s** às 10:23:40. Isso afeta só o "carimbo" de horário, não os dados, e **não altera os fluxos**.

## 5.1c Diagnósticos

**O que faz.** Decodifica o `Diagnostic Value` do LI‑7500DS. Pelo manual:
- os bits 0–3 dão a intensidade do sinal (valor × 6,67);
- os bits 4 a 7 (Sync, PLL, Detector, Chopper) valem 1 quando está tudo OK.

Também conta os diagnósticos do sônico e os valores −9999 (código de dado ausente).

```python
BITS_DIAG_7500 = {4: 'Sync', 5: 'PLL', 6: 'Detector', 7: 'Chopper'}

def decodificar_diag_7500(valor):
    linha = {'binario': format(valor, '08b'),              # 254 -> '11111110'
             'sinal_pelos_bits_0a3_%': (valor & 0b1111) * 6.67}
    for bit, nome in BITS_DIAG_7500.items():
        linha[nome] = 'OK' if (valor >> bit) & 1 else 'PROBLEMA'
    return linha
```

**Resultado:**
- `Diagnostic Value` = 254 em todos os registros: estado OK e sinal de ~93%.
- O sinal do IRGA (`CO2 Signal Strength`) ficou em ~91%, com a janela limpa.
- **Achado:** 17 registros seguidos (1,7 s) com **−9999 no sônico** (u, v, w, T), logo antes do pulo do relógio.

## 5.1d e 5.1e Estatísticas e gráfico das séries de 10 Hz

**Resultado das estatísticas:** as médias (ignorando os −9999) batem com a tabela `CAMPINA_CHUVOSO_30MIN.csv`. Isso mostra que **essa tabela marca o fim do intervalo**.

![Figura 1 – Séries de 10 Hz do arquivo de exemplo. A linha tracejada é a média dos 30 min.](CHUVOSO/figuras/01_series_10hz_arquivo_exemplo.png)

**O que a figura mostra.**
- O vento vertical (w) oscila em torno de zero.
- A temperatura sônica e o vapor d'água sobem e descem **juntos**. São as "bolhas" de ar quente e úmido saindo da vegetação, que geram H e LE positivos.

# 4. Etapa 5.2 – Controle de qualidade (Sabbatini et al., 2018, Step 1)

**Objetivo:** tirar os dados errados **sem apagar a turbulência verdadeira**. Os limites usados são os do **projeto EddyPro da Campina** (slides da professora). Onde os slides não definem um limite, usamos o do artigo. Cada teste gera uma **flag** para os 30 min:
- **0** = bom;
- **1** = moderado;
- **2** = ruim.

O dado original (`df`) nunca é alterado. O controle de qualidade trabalha numa cópia, `df_qc`.

```python
def flag_por_percentual(percentual):          # Tabela 2 do artigo
    if percentual <= 1:  return 0
    if percentual <= 3:  return 1
    return 2
```

## 5.2a Dado ausente (−9999 → NaN)

**Por que:** um único −9999 nas contas destruiria a média e a covariância.

```python
df_qc = df.copy()
numericas = df_qc.select_dtypes('number').columns
df_qc[numericas] = df_qc[numericas].mask(df_qc[numericas] == -9999)   # -> NaN
```

**Resultado:** 17 registros (0,094%) em u, v, w e T.

## 5.2b Diagnósticos e sinal do IRGA (só flags)

**Regra do artigo:** **nenhum registro é removido** nesta etapa. Só são geradas flags:
- **flag de diagnóstico:** 2 se algum diagnóstico indicar erro;
- **flag de sinal do IRGA:** pelo sinal médio, com > 90% → 0, 75–90% → 1 e < 75% → 2.

```python
sinal = df_qc['CO2 Signal Strength'].mean()
flag_sinal = 0 if sinal > 90 else (1 if sinal >= 75 else 2)

erro_7500   = ((diag & 0b11110000) != 0b11110000).sum()   # Sync/PLL/Detector/Chopper
erro_sonico = (df_qc['Anemometer Diagnostics'].dropna() != 0).sum()
flag_diag = 2 if (erro_7500 + erro_ds + erro_sonico) > 0 else 0
```

**Resultado:** sinal de 91%, flags 0 e 0. O sinal do IRGA cai com sujeira, chuva ou orvalho na janela do analisador.

## 5.2c Limites absolutos

**O que faz:** remove valores fisicamente impossíveis, pelas faixas do projeto da Campina (slide 28). O artigo usa faixas mais largas: w ±10 m/s, Ts −25 a 50 °C e H₂O 0–140 mmol/mol.

```python
LIMITES_ABSOLUTOS = {'U (m/s)': (-30, 30), 'V (m/s)': (-30, 30),
                     'W (m/s)': (-5, 5),   'T (C)': (10, 50),
                     'H2O (mmol/mol)': (5, 60)}

for col, (minimo, maximo) in LIMITES_ABSOLUTOS.items():
    fora = (df_qc[col] < minimo) | (df_qc[col] > maximo)
    df_qc[col] = df_qc[col].mask(fora)
```

**Resultado:** nada removido, flag 0.

## 5.2d Remoção de picos (despiking por mediana e MAD)

**O que é.** O método usa a **mediana**, em vez da média, para definir o que é "normal", porque um pico não consegue puxar a mediana:

> MAD = mediana(|x − mediana(x)|)  
> é pico se x estiver fora de **mediana ± h · MAD / 0,6745**, com **h = 7**

- **MAD / 0,6745** funciona como um "desvio padrão robusto", que o pico não infla.
- **h = 7** é um critério tolerante, para **não remover rajadas reais**.

**Exemplo didático:** w = 0,2; −0,1; 0,4; 0,0; −0,3; 0,1; **9,0** (m/s).
- Com média ± 3,5 desvios padrão, a faixa aceita vai de −10,5 a 13,2, e **o 9,0 passa despercebido**.
- Com mediana e MAD, a faixa aceita vai de −1,98 a 2,18, e **o 9,0 é detectado**.

```python
def remover_picos_mad(df_qc, colunas, h=7):
    for col in colunas:
        x = df_qc[col]
        mediana = x.median()
        mad = (x - mediana).abs().median()
        largura = h * mad / 0.6745
        pico = (x < mediana - largura) | (x > mediana + largura)
        df_qc[col] = x.mask(pico)
```

![Figura 2 – Despiking. As linhas tracejadas são os limites mediana ± 7·MAD/0,6745. Nenhum pico foi encontrado no exemplo.](CHUVOSO/figuras/02_despiking_arquivo_exemplo.png)

**Flag (projeto da Campina, slide 26):** até 5% de picos → 0; acima de 5% → 2.

**Resultado:** 0 picos, flag 0. As rajadas reais (por exemplo, w = −3,9 m/s às 10:15) ficaram bem dentro dos limites. Num teste com picos artificiais, eles foram detectados.

## 5.2e Completude do intervalo

**O que faz:** calcula o % de registros **originalmente** ausentes (linhas que faltam no arquivo mais os −9999) em relação aos 18 000 esperados. **Flag do projeto da Campina (slide 18):** até 10% (1 800 amostras) → 0; acima → 2. O artigo usa 1% / 3%.

```python
orig = (18000 - len(df_qc)) + n_ausentes_9999
flag_completude = flag_limite_unico(100 * orig / 18000, limite=10)
```

**Resultado:** 0,094%, flag 0. Sobraram 99,9% de dados válidos.

## 5.2f Interpolação das falhas curtas

**Regra do artigo:** depois de **todas** as remoções, falhas com **menos de 3 registros seguidos** (≤ 0,2 s) são preenchidas por interpolação linear. As falhas maiores continuam NaN.

```python
blocos = _blocos_de_falha(df_qc[col].isna())             # (inicio, fim, n) de cada falha
curtas = [b for b in blocos if b[2] <= 2]
interpolada = df_qc[col].interpolate(method='linear', limit_area='inside')
for i, f, _ in curtas:
    df_qc.iloc[i:f + 1, j] = interpolada.iloc[i:f + 1]
```

**Resultado:** nada interpolado, porque a única falha tinha 17 registros.

**Observação:** isso **não é** o mesmo que preencher fluxos de 30 min. Nesse caso o equivalente seria o *gap filling* (método MDS), que exige dados meteorológicos.

# 5. Etapa 5.3 – Rotação dupla de coordenadas

**O que é.** O sônico mede o vento nos **seus** eixos (x, y, z), mas as fórmulas supõem eixos ligados ao **vento**: u na direção do vento médio, e v e w médios iguais a zero. Por isso giramos o sistema em duas etapas:

1. **1ª rotação, em torno do eixo vertical**, por um ângulo **α**: o eixo u passa a apontar para o vento médio, e **v̄ = 0**.
2. **2ª rotação, em torno do novo eixo lateral**, por um ângulo **β**: o sistema é inclinado até **w̄ = 0**.

![Esquema 1 – 1ª rotação (vista de cima).](esquemas/rotacao_passo1_vista_de_cima.svg)

![Esquema 2 – 2ª rotação (vista de lado, ângulo exagerado).](esquemas/rotacao_passo2_vista_de_lado.svg)

**Por que a rotação dupla, e não o *planar fit*.** O artigo prefere o *planar fit*, mas ele exige ≥ 2 meses de dados. Com menos que isso, o artigo indica a rotação dupla. Nossos períodos têm 6 e 8 dias.

```python
alfa = np.arctan2(V.mean(), U.mean())                  # 1a rotacao
u1 =  U * np.cos(alfa) + V * np.sin(alfa)
v1 = -U * np.sin(alfa) + V * np.cos(alfa)              # media de v1 = 0

beta = np.arctan2(W.mean(), u1.mean())                 # 2a rotacao
u2 =  u1 * np.cos(beta) + W * np.sin(beta)
w2 = -u1 * np.sin(beta) + W * np.cos(beta)             # media de w2 = 0
```

![Figura 3 – Rotação com os dados reais: 17 983 registros de vento horizontal antes (a) e depois (b). A seta é o vento médio dos 30 min.](CHUVOSO/figuras/03_rotacao_dupla_arquivo_exemplo.png)

**Resultado:**
- **α = 142,2°** e **β = −0,14°**: o sônico está muito bem nivelado.
- Depois da rotação, v̄ = w̄ = 0, e a velocidade do vento ficou em 2,42 m/s.
- A velocidade do vento e a soma das variâncias não mudaram, o que confirma a conta.
- **Achado:** **sem rotação, o τ sairia com sinal errado.** O u′w′ passou de +0,45 para −0,48 m²/s².

# 6. Etapa 5.4 – Variáveis de cada registro, médias e flutuações

**Escolha da temperatura:** **temperatura sônica**, como no artigo (Step 9).
- O termistor do IRGA é lento e fica fora do volume medido pelo sônico.
- A covariância com w seria 57% menor com ele (0,090 contra 0,210).

**Média em bloco e decomposição de Reynolds.** Cada variável é separada em média de 30 min mais flutuação: **x = x̄ + x′**, ou seja, **x′ = x − x̄**.

```python
p = df['Pressure (kPa)'] * 10.0                 # pressao [hPa]
T = df['T (C)'] + 273.15                        # temperatura sonica [K]
e = df['H2O (mmol/mol)'] / 1000.0 * p           # pressao de vapor [hPa]
q = 0.622 * e / (p - (1 - 0.622) * e)           # umidade especifica [kg/kg]
cp = 1004.67 * (1 + 0.84 * q.mean())
theta = T * (1000.0 / p) ** (287.05 / cp)       # temperatura potencial [K]

for nome, col in {"u'": 'u_rot (m/s)', "w'": 'w_rot (m/s)',
                  "theta'": 'theta (K)', "q'": 'q (kg/kg)'}.items():
    df[nome] = df[col] - df[col].mean()          # flutuacao = valor - media
```

![Figura 4 – Flutuações de w, θ e q. No zoom (b), o ar que sobe (w′ > 0) é mais quente (θ′ > 0) e mais úmido (q′ > 0).](CHUVOSO/figuras/04_flutuacoes_arquivo_exemplo.png)

# 7. Etapa 5.5 – Covariâncias e fluxos

```python
def covariancia(a, b):                       # divisao por N-1, so pares validos
    m = a.notna() & b.notna()
    x, y = a[m], b[m]
    return ((x - x.mean()) * (y - y.mean())).sum() / (m.sum() - 1)

rho = p_med_Pa / (287.05 * T_med * (1 + 0.61 * q_med))     # densidade do ar
cp  = 1004.67 * (1 + 0.84 * q_med)                          # calor especifico
Lv  = (2.501 - 0.00237 * (T_med - 273.15)) * 1e6            # calor latente de vaporizacao

H   = rho * cp * covariancia(w, theta)       # fluxo de calor sensivel  [W m-2]
LE  = rho * Lv * covariancia(w, q)           # fluxo de calor latente   [W m-2]
tau = -rho * covariancia(u, w)               # fluxo de momento         [N m-2]
```

# 8. Variáveis calculadas

**Variáveis de cada registro de 10 Hz**

| Variável | Símbolo | Unidade | Cálculo |
|---|---|---|---|
| Pressão atmosférica | p | hPa | `Pressure (kPa)` × 10 |
| Temperatura absoluta (sônica) | T | K | T sônica (°C) + 273,15 |
| Pressão parcial de vapor d'água | e | hPa | fração molar de H₂O × p |
| Umidade específica | q | kg/kg | ε·e / [p − (1−ε)·e], ε = 0,622 |
| Temperatura potencial | θ | K | T·(p₀/p)^(Rd/cp), p₀ = 1000 hPa |
| Componente longitudinal do vento (rotacionada) | u | m/s | 5.3 |
| Componente lateral do vento (rotacionada) | v | m/s | 5.3 |
| Componente vertical do vento (rotacionada) | w | m/s | 5.3 |

**Flutuações turbulentas** (valor menos a média de 30 min)

| Variável | Símbolo | Desvio padrão no exemplo |
|---|---|---|
| Flutuação da velocidade longitudinal do vento | u′ | 1,38 m/s |
| Flutuação da velocidade vertical do vento | w′ | 0,84 m/s |
| Flutuação da temperatura potencial | θ′ | 0,48 K |
| Flutuação da umidade específica | q′ | 0,41 g/kg |

**Propriedades do ar** (com as médias de 30 min)

| Variável | Símbolo | Unidade | Fórmula | Exemplo |
|---|---|---|---|---|
| Densidade do ar úmido | ρ̄ | kg/m³ | p / [Rd·T·(1 + 0,61q)] | 1,140 |
| Calor específico do ar úmido a pressão constante | cp | J/(kg·K) | cpd·(1 + 0,84q) | 1017,6 |
| Calor latente de vaporização | Lv | J/kg | (2,501 − 0,00237·T[°C]) × 10⁶ | 2,427 × 10⁶ |

As constantes são Rd = 287,05 J/(kg·K), cpd = 1004,67 J/(kg·K), p₀ = 1000 hPa e ε = 0,622.

**Covariâncias e fluxos, comparados com o EddyPro (mesmos 30 min)**

| Variável | Símbolo | Unidade | Fórmula | Nosso cálculo | EddyPro | Diferença |
|---|---|---|---|---|---|---|
| Covariância vento vertical × temperatura potencial | w′θ′ | K·m/s | Σ(w′θ′)/(N−1) | 0,209 | – | – |
| Covariância vento vertical × umidade específica | w′q′ | (kg/kg)·m/s | Σ(w′q′)/(N−1) | 1,66 × 10⁻⁴ | – | – |
| Covariância vento longitudinal × vertical | u′w′ | m²/s² | Σ(u′w′)/(N−1) | −0,483 | – | – |
| **Fluxo de calor sensível** | H | W/m² | ρ̄·cp·w′θ′ | **242,8** | 235,0 | +3,4% |
| **Fluxo de calor latente** | LE | W/m² | ρ̄·Lv·w′q′ | **459,7** | 520,5 | −11,7% |
| **Fluxo de momento** | τ | N/m² | −ρ̄·u′w′ | **0,550** | 0,597* | −7,8% |

\* O EddyPro grava Tau = **−0,597** (ρ·u′w′), com o sinal contrário ao da folha.

# 9. Pontos para discutir com o professor

1. **As diferenças em relação ao EddyPro têm o sentido esperado:**
    - **H um pouco maior:** falta a correção de umidade na T sônica (Schotanus);
    - **LE menor:** faltam a correção WPL e a espectral, que pesam muito num IRGA de caminho aberto;
    - **τ menor:** falta a correção espectral.
2. **O sinal do τ:** o EddyPro grava Tau = ρ u′w′ (negativo), com o sinal oposto ao da folha.
3. **A rotação é indispensável para o τ:** sem ela, o sinal sai invertido.
4. **As flags:** o EddyPro deu flag 1 a esse intervalo, e nós demos 0. A diferença vem dos testes de estacionaridade e turbulência (Foken & Wichura), que não fizemos.
5. **A temperatura do ar no EddyPro:** ele usou o termistor do IRGA (32,1 °C) no ρ e no cp, mas a T sônica na covariância.
6. **A tabela `CAMPINA_CHUVOSO_30MIN.csv`:** marca o fim do intervalo.
7. **O intervalo de 08/03, 07:30–08:00:** teve sinal do IRGA de 32%, o que é provável chuva ou orvalho na janela. Deve receber flag 2 de sinal.
8. **Item pendente:** a direção do braço do sônico na torre (teste de setor de vento distorcido do artigo).

# 10. O que ficou de fora (limitações)

Estes passos do artigo ficaram de fora:
- correções espectrais;
- correção WPL;
- correção de umidade na T sônica;
- atraso temporal entre os sensores (separação de poucos centímetros: N +1 cm, E +5 cm, vertical −25 cm);
- testes de estacionaridade e turbulência;
- teste de setor de vento;
- testes de resolução de amplitude e de *drop-out*.

Detalhes em `00_comparacao_metodologia_Sabbatini2018.csv`.

# 11. Próximos passos

- **5.6:** juntar 5.1–5.5 numa função `processar_arquivo` e rodar os 247 arquivos. **Decisão:** rodar no computador local ou copiar os arquivos para a nuvem.
- **5.7–5.9:** série temporal, ciclo diário (média ± DP) e tabelas.
- **Etapa 6:** período seco (347 arquivos).
- **Etapa 7:** comparação com o EddyPro e chuvoso × seco.
- **Opcional:** teste de estacionaridade, correção de umidade na T sônica e atraso temporal.
