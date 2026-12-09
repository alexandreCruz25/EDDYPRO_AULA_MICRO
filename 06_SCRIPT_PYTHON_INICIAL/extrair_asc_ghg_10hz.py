# -*- coding: utf-8 -*-
"""
Created on Sun Dec  6 13:59:40 2026

@author: carla
"""

#%% 1. Bibliotecas

import os
import zipfile

#%% 2. Diretorios

base = r'C:\Users\carla\OneDrive\Documentos\POSDOC\CARLA\AULA_EDDYPRO'

chuvoso = os.path.join(base, '01_DADOS_BRUTOS_GHG',
                      'CHUVOSO_0403-0903_2026', 'fluxo')

seco = os.path.join(base, '01_DADOS_BRUTOS_GHG',
                   'SECO_2206-2906_2026', 'fluxo')

destino = os.path.join(base, '02_DADOS_ASC_10HZ')

#%% 3. Criar pastas de saida

destino_chuvoso = os.path.join(destino, 'CHUVOSO')
destino_seco = os.path.join(destino, 'SECO')

os.makedirs(destino_chuvoso, exist_ok=True)
os.makedirs(destino_seco, exist_ok=True)

#%% 4. Extrair os arquivos GHG

pastas = [chuvoso, seco]

saidas = [destino_chuvoso, destino_seco]

for pasta, saida in zip(pastas, saidas):

    for arquivo in sorted(os.listdir(pasta)):

        if arquivo.endswith('.ghg'):

            print('Extraindo:', arquivo)

            caminho = os.path.join(pasta, arquivo)

            with zipfile.ZipFile(caminho, 'r') as ghg:

                for nome in ghg.namelist():

                    if nome.endswith('.data'):

                        # Ler o conteudo do arquivo .data
                        dados = ghg.read(nome)

                        # Criar o nome com extensao .asc
                        nome_asc = os.path.basename(nome)
                        nome_asc = nome_asc.replace('.data', '.asc')

                        # Salvar o arquivo ASC
                        caminho_asc = os.path.join(saida, nome_asc)

                        with open(caminho_asc, 'wb') as f:
                            f.write(dados)

print('Extracao concluida!')

#%% 5. Conferir quantidade de arquivos

for pasta in saidas:

    arquivos = [a for a in os.listdir(pasta)
                if a.endswith('.asc')]

    print('Pasta:', pasta)
    print('Total de arquivos:', len(arquivos))
    print('-----------------------------')
    

#%% 6. Verificar o conteudo do ASC

arquivos = sorted(os.listdir(destino_chuvoso))

arquivo = os.path.join(destino_chuvoso, arquivos[0])

with open(arquivo, 'r', errors='replace') as f:

    for i in range(15):
        print(f.readline())
        
#%% 7. Abrir dados de 10 Hz

import pandas as pd

df = pd.read_csv(arquivo,
                 sep='\t',
                 skiprows=7)

print(df.head())
print(df.columns)
print(df.shape)