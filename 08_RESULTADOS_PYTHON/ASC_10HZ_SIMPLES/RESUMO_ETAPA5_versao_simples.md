---
title: "Etapa 5 (versão simples) – Fluxos calculados direto dos dados brutos de 10 Hz"
subtitle: "Atividade de micrometeorologia – Campina (ATTO, torre de 28 m) – períodos chuvoso (04–09/03/2026) e seco (22–29/06/2026)"
---

# 1. Objetivo

Calcular os fluxos de **calor sensível (H)**, **calor latente (LE)** e **momento (τ)** a cada 30 min diretamente dos arquivos brutos de 10 Hz (`.asc`). O cálculo usa **só a folha de equações** "Fluxos turbulentos" e **nenhum controle de qualidade**. Depois, os ciclos diários são comparados com os do EddyPro.

O único tratamento antes das contas foi:

1. trocar o código de dado ausente **−9999** por "vazio" (NaN);
2. aplicar a **rotação dupla** das componentes do vento.

A ideia (mensagem do colega David) é ver o quanto se chega perto do EddyPro só com a física da folha, e o que muda quando não há correções nem filtros.

| Item | Onde está |
|---|---|
| Funções | `scripts/funcoes_asc.py` (`processar_arquivo_simples`, `processar_pasta` e as funções que elas chamam) |
| Script do chuvoso | `scripts/04a_asc_simples_chuvoso.py` |
| Script do seco | `scripts/04a_asc_simples_seco.py` |
| Caminhos e constantes | `scripts/config.py` |
| Saídas | `08_RESULTADOS_PYTHON/ASC_10HZ_SIMPLES/{CHUVOSO,SECO}/{tabelas,figuras}` |

Os trechos de código abaixo foram resumidos (sem docstrings). A versão completa está em `funcoes_asc.py`.

# 2. Os dados de entrada

Cada arquivo `.asc` corresponde a **30 minutos** de medição:

- **7 linhas de cabeçalho** do instrumento;
- **1 linha com os nomes das colunas**;
- **18 000 linhas de dados** (10 por segundo × 1 800 segundos);
- **36 colunas**, separadas por tabulação.

O nome do arquivo marca o **início** do intervalo em UTC. Por exemplo, `2026-03-04T140000` corresponde a 14:00 UTC, que são 10:00 em Manaus.

| Período | Arquivos | Tamanho de cada arquivo |
|---|---|---|
| Chuvoso | 247 | ~4,6 MB |
| Seco | 347 | ~4,6 MB |
| **Total** | **594** | **~2,7 GB de texto** |

Das 36 colunas, **só 6 entram nas contas**:

| Coluna no `.asc` | Instrumento | Variável | Usada para |
|---|---|---|---|
| `U (m/s)` | Anemômetro sônico | Componente do vento no eixo x do sensor | Rotação → τ |
| `V (m/s)` | Anemômetro sônico | Componente do vento no eixo y do sensor | Rotação |
| `W (m/s)` | Anemômetro sônico | Componente vertical do vento | Rotação → H, LE e τ |
| `T (C)` | Anemômetro sônico | Temperatura sônica | Temperatura potencial → H |
| `H2O (mmol/mol)` | Analisador de gás (LI‑7500DS) | Fração molar de vapor d'água | Umidade específica → LE |
| `Pressure (kPa)` | Analisador de gás (LI‑7500DS) | Pressão atmosférica | θ, q e densidade do ar |

As colunas `Seconds` e `Nanoseconds` dão o horário de cada registro. As demais (CO₂, diagnósticos, tensões etc.) são lidas, mas não usadas nesta versão.

# 3. Como os dados foram extraídos sem pesar o computador

**O problema.** Abrir os 594 arquivos de uma vez daria cerca de 10,7 milhões de linhas × 36 colunas (~385 milhões de números). Isso ocuparia alguns GB de memória RAM e travaria um notebook comum.

**A solução: um arquivo por vez.** Para cada arquivo de 30 min, o laço faz:

1. **lê** o arquivo inteiro (~18 000 × 36);
2. **calcula** tudo o que precisa daquela meia hora;
3. **guarda uma única linha** com os resultados (fluxos, médias, ângulos, contagem de −9999);
4. **descarta** o arquivo da memória e passa para o próximo.

Assim, a memória usada fica sempre do tamanho de **um** arquivo (~5 MB), seja com 10 ou com 1 000 arquivos. No fim, os 18 000 registros de cada meia hora viram **uma linha** de uma tabela de 30 min: 247 linhas no chuvoso e 347 no seco.

Outras escolhas que deixam o processo leve:

- **Leitura rápida.** `pandas.read_csv` com separador de tabulação pula as 7 linhas de cabeçalho e lê todas as colunas de uma vez, com o leitor em C do pandas.
- **Contas vetorizadas.** Nenhuma conta percorre os registros um a um com `for`. Cada operação (rotação, flutuação, covariância) é feita sobre a coluna inteira de uma vez, o que é muito mais rápido.
- **Erro não interrompe o laço.** Se um arquivo tiver problema, o erro é anotado na tabela `02_arquivos_com_erro.csv` e o laço continua. Nos dois períodos, nenhum arquivo deu erro.
- **O laço roda uma vez só.** A tabela de 30 min é salva (`01_fluxos_30min_simples.csv`). O ciclo diário e as comparações leem essa tabela, sem voltar aos arquivos brutos.

```python
def ler_asc(caminho):
    df = pd.read_csv(caminho, sep='\t', skiprows=7,           # pula o cabecalho
                     dtype={'Date': str, 'Time': str})
    df = df.drop(columns='DATAH')                             # so marca o tipo da linha
    tempo = pd.to_datetime(df['Seconds'] * 1_000_000_000 + df['Nanoseconds'],
                           unit='ns', utc=True)
    df['datetime_utc'] = tempo
    df['datetime_local'] = tempo.dt.tz_convert('America/Manaus')
    return df, cabecalho


def processar_pasta(arquivos, funcao=processar_arquivo_simples):
    linhas, erros = [], []
    for i, arq in enumerate(arquivos, start=1):
        try:
            linhas.append(funcao(arq))        # 1 arquivo de 30 min -> 1 linha
        except Exception as erro:
            erros.append({'arquivo': Path(arq).name, 'erro': repr(erro)})
        if i % 25 == 0:
            print(f'  {i}/{len(arquivos)} arquivos')
    return pd.DataFrame(linhas), pd.DataFrame(erros)
```

A função aplicada a cada arquivo encadeia os passos da seção 4:

```python
def processar_arquivo_simples(caminho):
    df, _        = ler_asc(caminho)                  # leitura
    df_qc, aus, _ = tratar_ausentes(df)              # 4.1  -9999 -> NaN
    df_rot, ang, _ = rotacao_dupla(df_qc)            # 4.2  rotacao dupla
    df_f, med, _ = variaveis_e_flutuacoes(df_rot)    # 4.3 e 4.4  p, T, e, q, theta e flutuacoes
    flx, _       = calcular_fluxos(df_f, med)        # 4.5 a 4.7  covariancias, rho, cp, Lv, H, LE, tau
    return {...}                                     # uma linha da tabela de 30 min
```

# 4. Passo a passo do cálculo (em cada arquivo de 30 min)

Notação usada nesta seção:

- **barra** em cima ($\overline{x}$) = média dos 30 min (média em bloco);
- **apóstrofo** ($x'$) = flutuação, ou seja, o valor de cada registro menos a média;
- **colunas do `.asc`** aparecem em `fonte de código`.

## 4.1 Dado ausente: −9999 → NaN

O SmartFlux grava **−9999** quando um sensor não entregou o valor. Esse número não é uma medida, e se entrasse nas médias estragaria tudo. Por isso ele é trocado por **NaN** ("vazio"), e as médias e covariâncias usam só os registros válidos. **Isso não é controle de qualidade**: nenhum dado medido é removido, só o código de "sem dado".

```python
df_qc[numericas] = df_qc[numericas].mask(df_qc[numericas] == -9999)
```

| Período | Meias horas com −9999 | Em quais sensores |
|---|---|---|
| Chuvoso | 4 de 247 | só no anemômetro sônico (U, V, W, T juntos) |
| Seco | 4 de 347 (23/06 13:30: 1 registro; 25/06 15:30: 171; 25/06 16:00: 10; 28/06 20:00: 10) | só no anemômetro sônico |

## 4.2 Rotação dupla das componentes do vento

O anemômetro mede o vento nos **eixos dele**, que não coincidem com a direção do vento. Além disso, o sensor nunca está perfeitamente nivelado e o terreno pode ter inclinação. A rotação dupla gira o sistema de eixos para que:

- o eixo **x** aponte na **direção do vento médio**, de modo que $\overline{v}=0$;
- o eixo **z** fique **perpendicular ao escoamento médio**, de modo que $\overline{w}=0$.

**1ª rotação, em torno do eixo vertical: alinha x com o vento médio.**

$$\alpha=\operatorname{atan2}\left(\overline{V},\overline{U}\right)$$
$$u_1=U\cos\alpha+V\sin\alpha \qquad v_1=-U\sin\alpha+V\cos\alpha$$

**2ª rotação, em torno do novo eixo y: zera a média de w.**

$$\beta=\operatorname{atan2}\left(\overline{W},\overline{u_1}\right)$$
$$u_{rot}=u_1\cos\beta+W\sin\beta \qquad w_{rot}=-u_1\sin\beta+W\cos\beta \qquad v_{rot}=v_1$$

Com os nomes das colunas:

- `alfa = atan2( média de V (m/s) , média de U (m/s) )`;
- `u1 = U (m/s)·cos(alfa) + V (m/s)·sin(alfa)`;
- `v_rot (m/s) = −U (m/s)·sin(alfa) + V (m/s)·cos(alfa)`;
- `beta = atan2( média de W (m/s) , média de u1 )`;
- `u_rot (m/s) = u1·cos(beta) + W (m/s)·sin(beta)`;
- `w_rot (m/s) = −u1·sin(beta) + W (m/s)·cos(beta)`.

Os ângulos α e β são calculados **de novo em cada meia hora** e ficam salvos na tabela (`alfa_graus`, `beta_graus`). A rotação não muda a "quantidade" de turbulência: a soma das variâncias de u, v e w é a mesma antes e depois.

<figure>
<img src="../ASC_10HZ/esquemas/rotacao_passo1_vista_de_cima.svg" alt="Primeira rotação, vista de cima" />
<figcaption>1ª rotação (vista de cima): os eixos giram de α em torno do eixo vertical até x apontar para o vento médio.</figcaption>
</figure>

<figure>
<img src="../ASC_10HZ/esquemas/rotacao_passo2_vista_de_lado.svg" alt="Segunda rotação, vista de lado" />
<figcaption>2ª rotação (vista de lado): os eixos giram de β em torno do novo eixo y até a média de w ficar zero.</figcaption>
</figure>

```python
alfa = np.arctan2(V.mean(), U.mean())                  # 1a rotacao
u1 =  U * np.cos(alfa) + V * np.sin(alfa)
v1 = -U * np.sin(alfa) + V * np.cos(alfa)              # media de v1 = 0

beta = np.arctan2(W.mean(), u1.mean())                 # 2a rotacao
u2 =  u1 * np.cos(beta) + W * np.sin(beta)
w2 = -u1 * np.sin(beta) + W * np.cos(beta)             # media de w2 = 0
```

A seção 5 explica por que a rotação foi mantida mesmo na versão simples.

## 4.3 Variáveis de cada registro (10 Hz)

Para cada um dos 18 000 registros:

| Variável (nome) | Símbolo | Fórmula | Operação com as colunas | Unidade |
|---|---|---|---|---|
| Pressão atmosférica | $p$ | $p = p_{kPa}\times 10$ | `p (hPa) = Pressure (kPa) × 10` | hPa |
| Temperatura sônica absoluta | $T$ | $T = T_{°C}+273{,}15$ | `T (K) = T (C) + 273,15` | K |
| Pressão de vapor d'água | $e$ | $e = x_{H_2O}\,p$ | `e (hPa) = [H2O (mmol/mol) / 1000] × p (hPa)` | hPa |
| Umidade específica | $q$ | $q=\dfrac{\varepsilon\,e}{p-(1-\varepsilon)\,e}$ | `q (kg/kg) = 0,622·e / (p − 0,378·e)` | kg kg⁻¹ |
| Calor específico do ar úmido (para θ) | $c_p$ | $c_p=c_{pd}\,(1+0{,}84\,\overline{q})$ | `cp = 1004,67 × (1 + 0,84 × média de q)` | J kg⁻¹ K⁻¹ |
| Temperatura potencial | $\theta$ | $\theta=T\left(\dfrac{p_0}{p}\right)^{R_d/c_p}$ | `theta (K) = T (K) × (1000 / p (hPa)) ^ (287,05 / cp)` | K |

A fração molar de vapor ($x_{H_2O}$) vem em mmol/mol e é dividida por 1000 para ficar em mol/mol. Para θ foi usada a **temperatura sônica**, que tem resposta rápida (10 Hz). A temperatura do termistor do IRGA (`Temperature (C)`) responde devagar demais para covariância.

Constantes:

| Constante | Valor |
|---|---|
| $R_d$ (constante do ar seco) | 287,05 J kg⁻¹ K⁻¹ |
| $c_{pd}$ (calor específico do ar seco) | 1004,67 J kg⁻¹ K⁻¹ |
| $p_0$ (pressão de referência) | 1000 hPa |
| $\varepsilon$ (razão $R_d/R_v$) | 0,622 |

```python
p = df['Pressure (kPa)'] * 10.0
T = df['T (C)'] + 273.15
e = df['H2O (mmol/mol)'] / 1000.0 * p
q = EPS * e / (p - (1 - EPS) * e)
cp = CPD * (1 + 0.84 * q.mean())
theta = T * (P0 / p) ** (RD / cp)
```

## 4.4 Médias e flutuações (decomposição de Reynolds)

Cada variável foi separada em média dos 30 min e flutuação. A flutuação é a parte turbulenta, que transporta calor, vapor e momento:

$$x = \overline{x} + x' \quad\Rightarrow\quad x' = x-\overline{x}$$

| Flutuação | Operação com as colunas |
|---|---|
| $u'$ (flutuação do vento longitudinal) | `u' = u_rot (m/s) − média de u_rot (m/s)` |
| $w'$ (flutuação do vento vertical) | `w' = w_rot (m/s) − média de w_rot (m/s)` |
| $\theta'$ (flutuação da temperatura potencial) | `theta' = theta (K) − média de theta (K)` |
| $q'$ (flutuação da umidade específica) | `q' = q (kg/kg) − média de q (kg/kg)` |

## 4.5 Covariâncias

A covariância é a média do produto das flutuações, com divisão por N − 1. Ela usa só os registros em que as duas variáveis são válidas.

$$\overline{w'\theta'}=\frac{1}{N-1}\sum_{i=1}^{N}w'_i\,\theta'_i \qquad \overline{w'q'}=\frac{1}{N-1}\sum_{i=1}^{N}w'_i\,q'_i \qquad \overline{u'w'}=\frac{1}{N-1}\sum_{i=1}^{N}u'_i\,w'_i$$

| Covariância (nome) | Operação com as colunas | Unidade |
|---|---|---|
| Fluxo cinemático de calor | `cov_w_theta = soma[ w' × theta' ] / (N − 1)` | K m s⁻¹ |
| Fluxo cinemático de vapor | `cov_w_q = soma[ w' × q' ] / (N − 1)` | kg kg⁻¹ m s⁻¹ |
| Fluxo cinemático de momento | `cov_u_w = soma[ u' × w' ] / (N − 1)` | m² s⁻² |

```python
def covariancia(a, b):
    m = a.notna() & b.notna()                 # so registros validos nas duas
    x, y = a[m], b[m]
    return ((x - x.mean()) * (y - y.mean())).sum() / (m.sum() - 1)
```

## 4.6 Propriedades do ar (com as médias dos 30 min)

| Variável (nome) | Símbolo | Fórmula | Operação com as colunas | Unidade |
|---|---|---|---|---|
| Densidade do ar úmido | $\rho$ | $\rho=\dfrac{\overline{p}}{R_d\,\overline{T}\,(1+0{,}61\,\overline{q})}$ | `rho = [média de p (hPa) × 100] / [287,05 × média de T (K) × (1 + 0,61 × média de q)]` | kg m⁻³ |
| Calor específico do ar úmido | $c_p$ | $c_p=c_{pd}(1+0{,}84\,\overline{q})$ | `cp = 1004,67 × (1 + 0,84 × média de q)` | J kg⁻¹ K⁻¹ |
| Calor latente de vaporização | $L_v$ | $L_v=(2{,}501-0{,}00237\,\overline{T}_{°C})\times10^6$ | `Lv = (2,501 − 0,00237 × média de T (C)) × 10^6` | J kg⁻¹ |

Na densidade, a pressão é multiplicada por 100 para passar de hPa para Pa.

## 4.7 Fluxos

| Fluxo (nome) | Símbolo | Fórmula da folha | Operação | Unidade |
|---|---|---|---|---|
| Fluxo de calor sensível | $H$ | $H=\rho\,c_p\,\overline{w'\theta'}$ | `H = rho × cp × cov_w_theta` | W m⁻² |
| Fluxo de calor latente | $LE$ | $LE=\rho\,L_v\,\overline{w'q'}$ | `LE = rho × Lv × cov_w_q` | W m⁻² |
| Fluxo de momento (tensão de cisalhamento), convenção da folha | $\tau$ | $\tau=-\rho\,\overline{u'w'}$ | `Tau_folha = −rho × cov_u_w` | N m⁻² |
| Fluxo de momento, convenção do EddyPro (**usado nos gráficos**) | $\tau_{EP}$ | $\tau_{EP}=\rho\,\overline{u'w'}$ | `Tau_conv_eddypro = rho × cov_u_w` | N m⁻² |
| Velocidade de fricção | $u_*$ | $u_*=\sqrt{\lvert\tau\rvert/\rho}$ | `u_star = raiz( |Tau_folha| / rho )` | m s⁻¹ |

```python
rho = p_pa / (RD * T_k * (1 + 0.61 * q))
cp  = CPD * (1 + 0.84 * q)
Lv  = (2.501 - 0.00237 * (T_k - 273.15)) * 1e6
H   = rho * cp * cov_wtheta
LE  = rho * Lv * cov_wq
tau = -rho * cov_uw                       # convencao da folha (positivo)
```

## 4.8 Exemplo numérico: 04/03/2026, 10:00–10:30 (hora local)

Valores do arquivo `2026-03-04T140000_smart3-00278.asc`, linha correspondente da tabela `01_fluxos_30min_simples.csv`:

| Grandeza | Valor |
|---|---|
| Registros / registros com −9999 | 18 000 / 17 (só no sônico) |
| α / β | 142,15° / −0,14° |
| Vento médio depois da rotação ($\overline{u}_{rot}$) | 2,42 m s⁻¹ |
| $\overline{T}$ sônica / $\overline{p}$ / $\overline{q}$ | 31,31 °C / 1005,51 hPa / 0,01529 kg kg⁻¹ |
| $\rho$ | 1,140 kg m⁻³ |
| $c_p$ | 1017,6 J kg⁻¹ K⁻¹ |
| $L_v$ | 2,4268 × 10⁶ J kg⁻¹ |
| $\overline{w'\theta'}$ | 0,2094 K m s⁻¹ |
| $\overline{w'q'}$ | 1,662 × 10⁻⁴ kg kg⁻¹ m s⁻¹ |
| $\overline{u'w'}$ | −0,4829 m² s⁻² |

Os fluxos dessa meia hora:

- **H** = 1,140 × 1017,6 × 0,2094 = **242,8 W m⁻²**
- **LE** = 1,140 × 2,4268 × 10⁶ × 1,662 × 10⁻⁴ = **459,7 W m⁻²**
- **τ (folha)** = −1,140 × (−0,4829) = **+0,550 N m⁻²**; na convenção do EddyPro, **−0,550 N m⁻²**
- **u\*** = √(0,550 / 1,140) = **0,695 m s⁻¹**

Na mesma meia hora, a diferença em relação ao EddyPro foi de **+3,4 % no H**, **−11,7 % no LE** e **−7,8 % no τ**.

# 5. Fluxo de momento: o que é, por que a rotação dupla e por que o sinal é negativo

## 5.1 O que é o fluxo de momento

O vento carrega **momento** (massa × velocidade) na direção horizontal. Perto da superfície, o atrito com a vegetação freia o ar, então a velocidade do vento cresce com a altura. A turbulência mistura o ar entre os níveis:

- quando um turbilhão **desce** ($w'<0$), traz ar de cima, que é **mais rápido** ($u'>0$);
- quando um turbilhão **sobe** ($w'>0$), leva ar de baixo, que é **mais lento** ($u'<0$).

Nos dois casos o produto $u'w'$ é **negativo**. Na média dos 30 min, $\overline{u'w'}<0$: o momento está sendo **transportado para baixo**, da atmosfera para a superfície, onde é "gasto" pelo atrito com a vegetação.

Multiplicado pela densidade do ar, esse transporte é a **tensão de cisalhamento** (τ). Ela é a força de arrasto que o vento faz por unidade de área da superfície, em N m⁻². A velocidade de fricção $u_*$ é a mesma informação em unidade de velocidade. Ela mede a intensidade da turbulência gerada mecanicamente pelo vento.

| Turbilhão | $w'$ | $u'$ | $u'w'$ |
|---|---|---|---|
| Desce, trazendo ar rápido de cima | − | + | **−** |
| Sobe, levando ar lento de baixo | + | − | **−** |
| Casos contrários (menos frequentes) | ± | ± | + |
| **Média dos 30 min** | | | **negativa** |

## 5.2 Por que o sinal é negativo nos gráficos

O sinal depende só da **convenção**, já que a física é a mesma:

- **Folha de equações:** $\tau=-\rho\,\overline{u'w'}$. Como $\overline{u'w'}<0$, o sinal de menos deixa τ **positivo**, ou seja, a folha mostra a intensidade da tensão.
- **EddyPro:** grava `Tau` $=\rho\,\overline{u'w'}$, **sem o sinal de menos**. Por isso o τ do EddyPro é **negativo**, mostrando que o momento vai **para baixo**.

O código guarda os dois (`Tau_folha` e `Tau_conv_eddypro`, que só diferem no sinal). **Nos gráficos foi usado o da convenção do EddyPro (negativo)**, para que as curvas calculadas e as do EddyPro fiquem lado a lado no mesmo sentido.

## 5.3 Por que mantivemos a rotação dupla mesmo na versão simples

A versão simples não tem controle de qualidade, mas a rotação **não é um filtro**: nenhum dado é removido. Ela só **troca o sistema de eixos** para que u e w signifiquem o que a fórmula pressupõe:

- **u** é o vento **na direção do vento médio**;
- **w** é o vento **perpendicular ao escoamento médio**.

Sem a rotação, $\overline{U'W'}$ calculado nos eixos do sensor **não é** o fluxo de momento:

1. **O sinal pode sair trocado.** U é o vento no eixo x do anemômetro, que aponta numa direção fixa. Se o vento vem do lado oposto, U médio é negativo e o sinal de $\overline{U'W'}$ se inverte. Isso aconteceu no arquivo de exemplo (04/03, 10:00–10:30). O vento médio estava a α = 142° do eixo x ($\overline{U}=-1{,}91$ e $\overline{V}=+1{,}48$ m s⁻¹). Então:
    - **sem rotação:** $\overline{U'W'}=+0{,}451$ m² s⁻², sinal **errado**, sugerindo momento subindo;
    - **com rotação:** $\overline{u'w'}=-0{,}483$ m² s⁻², sinal **correto**, momento descendo.
2. **Parte do fluxo fica "escondida" no eixo y.** Sem rotação, parte do transporte aparece em $\overline{V'W'}$, que valeu −0,212 m² s⁻² no exemplo, e se perde. A rotação junta tudo na direção do vento médio.
3. **Um sensor um pouco inclinado contamina o w.** Se o anemômetro não está perfeitamente nivelado, um pedaço do vento horizontal entra no w medido ($\overline{W}\ne0$). Isso mistura a variância de u na covariância. A 2ª rotação (β) corrige isso. Para H e LE o efeito é pequeno, mas para τ ele é direto, porque τ é a covariância entre o próprio u e o w.

Ou seja, sem rotação o τ do nosso cálculo **não seria comparável** com o do EddyPro, nem em sinal nem em valor. Por isso a rotação dupla foi mantida.

**Por que a dupla, e não o *planar fit*?** O *planar fit* (preferido por Sabbatini et al., 2018) ajusta um plano a semanas de dados e precisa de pelo menos ~2 meses. Nossos períodos têm 6 e 8 dias, e para esses casos o próprio artigo indica a rotação dupla.

# 6. Do fluxo de 30 min ao ciclo diário

A tabela de 30 min (`01_fluxos_30min_simples.csv`) foi organizada no mesmo formato da tabela do EddyPro:

1. **Horário de cada meia hora = FIM do intervalo, em hora local**, como no EddyPro. Exemplo: o arquivo 14:00 UTC vira 10:30 local.
2. **Dia/noite** pela elevação do Sol no meio do intervalo (> 0 = dia).
3. **Ciclo diário:** para cada horário (00:30, 01:00, …, 24:00), a **média ± 1 desvio padrão** de todos os dias do período.
4. **Sem filtro:** todas as meias horas entram, inclusive as problemáticas, para ver como o "possível erro" se comporta sem tratamento.

```python
serie = pd.DataFrame({
    'H':   t30['H (W/m2)'].values,
    'LE':  t30['LE (W/m2)'].values,
    'Tau': t30['Tau_conv_eddypro (N/m2)'].values,     # convencao do EddyPro
}, index=pd.DatetimeIndex(fim_utc).tz_convert('America/Manaus'))
serie['dia'] = (np.asarray(elevacao_solar(meio, LATITUDE, LONGITUDE)) > 0).astype(int)
ciclo_simples = ciclo_diario(serie, ['H', 'LE', 'Tau'])
```

# 7. Resultados

## 7.1 Processamento

| | Chuvoso | Seco |
|---|---|---|
| Arquivos (meias horas) | 247 | 347 |
| Arquivos com erro | 0 | 0 |
| Meias horas com −9999 | 4 (só no sônico) | 4 (só no sônico) |
| Arquivos incompletos | 2 (09/03 03:30 e 04:00, com 17 980 e 18 020 registros) | 0 |

## 7.2 Comparação com o EddyPro, meia hora a meia hora (sem as meias horas com flag 2 do EddyPro)

| Fluxo | Chuvoso: r | Chuvoso: inclinação | Seco: r | Seco: inclinação |
|---|---|---|---|---|
| H | 0,996 | 1,14 | 0,989 | 1,00 |
| LE | 0,94 | 0,83 | 0,994 | 0,89 |
| τ | 0,987 | 0,79 | 0,986 | 0,86 |

A inclinação é o valor nosso dividido pelo do EddyPro, na reta de ajuste. Por exemplo, 0,83 quer dizer que o nosso valor fica ~17 % abaixo.

**Leitura:**

- Mesmo sem nenhuma correção, os fluxos acompanham os do EddyPro muito de perto (r de 0,94 a 0,996).
- O **LE** e o **τ** ficam sistematicamente abaixo, por causa das correções que não aplicamos (seção 8).
- O **H** fica igual ou um pouco acima. No chuvoso, ele fica acima provavelmente porque a temperatura sônica foi usada sem a correção de umidade (SND).

## 7.3 Meias horas problemáticas (aparecem só no nosso ciclo)

| Meia hora (fim, local) | O que aconteceu | EddyPro |
|---|---|---|
| 06/03 22:00 (chuvoso) | H = −937 W m⁻², β = 36° (escoamento muito inclinado) | flag 2, removida |
| 08/03 07:30 (chuvoso) | H = −1590 W m⁻² | −1320 W m⁻², flag 1 (fica também no ciclo do EddyPro) |
| 25/06 15:30 (seco) | H = −755 W m⁻², LE = −199 W m⁻², β = 16°, 171 registros −9999 no sônico | flag 2, removida |

Essas poucas meias horas viram **picos isolados** no ciclo diário médio e aumentam muito o desvio padrão naquele horário. No seco também aparece uma queda do LE à noite (~21:30–22:00) que só existe no nosso ciclo. **A diferença mais visível entre os ciclos vem do controle de qualidade, não das correções.**

## 7.4 Figuras

**Chuvoso: comparação com o EddyPro (H, LE e τ)**

![](CHUVOSO/figuras/03_ciclo_diario_simples_x_eddypro_3paineis.png)

**Chuvoso: comparação com o EddyPro (H e LE no mesmo painel)**

![](CHUVOSO/figuras/04_ciclo_diario_simples_x_eddypro_H_LE_juntos.png)

**Seco: comparação com o EddyPro (H, LE e τ)**

![](SECO/figuras/03_ciclo_diario_simples_x_eddypro_3paineis.png)

**Seco: comparação com o EddyPro (H e LE no mesmo painel)**

![](SECO/figuras/04_ciclo_diario_simples_x_eddypro_H_LE_juntos.png)

# 8. O que ficou de fora (diferenças em relação ao EddyPro)

| Etapa do EddyPro | O que faz | Efeito esperado de não aplicar |
|---|---|---|
| Controle de qualidade (picos, limites, diagnósticos, flags 0/1/2) | Remove dados e meias horas ruins | Picos isolados no ciclo (seção 7.3) |
| Correção de densidade WPL (Webb et al., 1980) | Corrige o efeito da expansão do ar no vapor medido pelo IRGA | LE um pouco **menor** |
| Correções espectrais | Repõem a turbulência perdida pela resposta limitada dos sensores e pela distância entre eles | LE e τ **menores** |
| Correção de umidade na T sônica (SND, Schotanus et al., 1983) | A T sônica é quase a temperatura virtual | H um pouco **maior** |
| Defasagem (*time lag*) entre sônico e IRGA | Alinha no tempo o w e o vapor | LE um pouco **menor** |
| Testes de estacionaridade e turbulência (Foken & Wichura, 1996) | Base das flags 0/1/2 | Meias horas ruins ficam na média |

# 9. Referências

| Referência | Para que usamos |
|---|---|
| Folha "Fluxos turbulentos" (professor) | Todas as equações: q, θ, ρ, cp, Lv, covariâncias, H, LE e τ |
| Sabbatini et al. (2018), *International Agrophysics* 32: 495–515 | Ordem do processamento e escolha da rotação dupla para períodos curtos |
| Wilczak, Oncley & Stage (2001), *Boundary-Layer Meteorology*; Aubinet et al. (2000) | Rotação dupla de coordenadas |
| Slides "Processamento de dados de fluxo no EddyPro" (C. S. Farias) | Configuração do EddyPro com que comparamos |
| Webb, Pearman & Leuning (1980); Schotanus et al. (1983); Foken & Wichura (1996) | Correções e testes do EddyPro **não aplicados** aqui |
