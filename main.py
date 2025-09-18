import pandas as pd
import json
import os
import time
import requests
import zipfile
import argparse
import unicodedata
import re
from datetime import datetime

# --- CONFIGURAÇÃO ---
# Mês e ano de referência para o cálculo. Altere conforme necessário.
MES_REFERENCIA = 5
ANO_REFERENCIA = 2025

# --- CONFIGURAÇÃO DA API ---
# Altere para True para usar a API real do Gemini. False usará a simulação.
USE_REAL_API = False
# Obtenha sua chave de API do Google AI Studio e coloque aqui, ou defina como variável de ambiente.
API_KEY = os.getenv("GEMINI_API_KEY", "COLOQUE_SUA_API_KEY_AQUI")
GEMINI_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={API_KEY}"


# --- CONFIGURAÇÃO DE ARQUIVOS ---
# Mapeamento dos nomes dos arquivos Excel ESPERADOS DENTRO do arquivo ZIP.
ARQUIVOS_ENTRADA = {
    "ativos": "ATIVOS.xlsx",
    "ferias": "FÉRIAS.xlsx",
    "desligados": "DESLIGADOS.xlsx",
    "cadastral": "ADMISSÃO ABRIL.xlsx",
    "sindicatos": "Base sindicato x valor.xlsx",
    "feriados": "Base dias uteis.xlsx",
    "afastamentos": "AFASTAMENTOS.xlsx",
    "exterior": "EXTERIOR.xlsx"
}
# Nome do arquivo de saída final
ARQUIVO_SAIDA = f"VR_MENSAL_{str(MES_REFERENCIA).zfill(2)}_{ANO_REFERENCIA}_FINAL.xlsx"


def normalize_text(text):
    """Normaliza o texto: minúsculas, sem acentos, espaços por underscore."""
    if not isinstance(text, str):
        return text
    text = text.strip() # Remove espaços em branco do início e do fim
    # Remove acentos
    nfkd_form = unicodedata.normalize('NFKD', text)
    only_ascii = nfkd_form.encode('ASCII', 'ignore')
    text = only_ascii.decode('utf-8')
    # Minúsculas e substitui espaços/caracteres especiais
    text = text.lower().replace(' ', '_').replace('-', '_')
    return text

def normalize_columns(df):
    """Normaliza os nomes das colunas de um DataFrame."""
    df.columns = [normalize_text(col) for col in df.columns]
    return df

def check_merge_keys(left_df, right_df, left_name, right_name, key=None, key_left=None, key_right=None):
    """Verifica se as chaves de fusão existem nos DataFrames e informa o erro."""
    if key:
        key_left = key
        key_right = key

    if key_left not in left_df.columns:
        print(f"\n--- ERRO DE DADOS ---")
        print(f"A coluna-chave '{key_left}' para a junção não foi encontrada na planilha '{left_name}'.")
        print(f"Colunas que foram encontradas em '{left_name}': {left_df.columns.tolist()}")
        print(f"Verifique se o nome da coluna está correto no arquivo Excel original.")
        print(f"----------------------")
        return False
    if key_right not in right_df.columns:
        print(f"\n--- ERRO DE DADOS ---")
        print(f"A coluna-chave '{key_right}' para a junção não foi encontrada na planilha '{right_name}'.")
        print(f"Colunas que foram encontradas em '{right_name}': {right_df.columns.tolist()}")
        print(f"Verifique se o nome da coluna está correto no arquivo Excel original.")
        print(f"----------------------")
        return False
    return True


def chamar_modelo_ia_real(prompt):
    """
    Realiza uma chamada real à API do Gemini, com tratamento de erros e retentativas.
    """
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "topP": 1,
            "topK": 1,
            "maxOutputTokens": 2048,
        }
    }
    
    retries = 3
    delay = 2 # segundos
    for attempt in range(retries):
        try:
            response = requests.post(GEMINI_API_URL, headers=headers, json=payload, timeout=60)
            response.raise_for_status() # Lança um erro para respostas HTTP 4xx/5xx

            response_json = response.json()
            text_content = response_json['candidates'][0]['content']['parts'][0]['text']
            
            if "```json" in text_content:
                text_content = text_content.split("```json")[1].split("```")[0].strip()

            return json.loads(text_content)

        except requests.exceptions.RequestException as e:
            print(f"  [API] Tentativa {attempt + 1} falhou com erro de rede: {e}")
            if attempt < retries - 1:
                time.sleep(delay * (2 ** attempt)) # Exponential backoff
            else:
                print("  [API] Todas as tentativas de chamada à API falharam.")
                return None
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            print(f"  [API] Erro ao processar a resposta da API: {e}")
            print(f"  [API] Resposta recebida: {response.text}")
            return None

def chamar_modelo_ia_mock(prompt):
    """
    Simula uma chamada a um modelo de IA, calculando um valor realista com base
    nos dados do prompt para tornar a simulação fiel à realidade.
    """
    try:
        # Extrai o valor diário do VR do prompt usando regex para um parse robusto
        match = re.search(r"Valor Diário VR \(Sindicato\): ([\d\.]+)", prompt)
        
        valor_diario = 0.0
        if match:
            # Converte o valor encontrado para float
            valor_diario = float(match.group(1))

        # Simula um número padrão de dias trabalhados
        dias_a_pagar = 21 
        valor_total_calculado = dias_a_pagar * valor_diario
        
        return {
            "dias_a_pagar": dias_a_pagar,
            "valor_total_vr": round(valor_total_calculado, 2),
            "justificativa": f"Cálculo SIMULADO: {dias_a_pagar} dias * R${valor_diario:.2f} (valor diário)."
        }
    except (ValueError, TypeError):
        # Fallback caso o valor no prompt não seja um número válido
        return {
            "dias_a_pagar": 0,
            "valor_total_vr": 0.0,
            "justificativa": "ERRO na simulação: Não foi possível extrair ou calcular o valor diário do prompt."
        }

def chamar_modelo_ia(prompt):
    """Função de fachada que decide entre a chamada real e a simulada."""
    if USE_REAL_API:
        return chamar_modelo_ia_real(prompt)
    else:
        return chamar_modelo_ia_mock(prompt)

def chamar_analista_ia_real(prompt):
    """
    Realiza uma chamada real à API do Gemini para análise de texto.
    """
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.5,
            "topP": 1,
            "topK": 1,
            "maxOutputTokens": 2048,
        }
    }
    
    retries = 3
    delay = 2 # segundos
    for attempt in range(retries):
        try:
            response = requests.post(GEMINI_API_URL, headers=headers, json=payload, timeout=60)
            response.raise_for_status()

            response_json = response.json()
            text_content = response_json['candidates'][0]['content']['parts'][0]['text']
            return text_content.strip()

        except requests.exceptions.RequestException as e:
            print(f"  [API] Tentativa {attempt + 1} falhou com erro de rede: {e}")
            if attempt < retries - 1:
                time.sleep(delay * (2 ** attempt))
            else:
                print("  [API] Todas as tentativas de chamada à API falharam.")
                return "Desculpe, não foi possível conectar à IA para análise no momento."
        except (KeyError, IndexError) as e:
            print(f"  [API] Erro ao processar a resposta da API: {e}")
            print(f"  [API] Resposta recebida: {response.text}")
            return "Desculpe, a resposta da IA veio em um formato inesperado."

def chamar_analista_ia_mock(prompt):
    """Simula uma chamada à IA para análise de forma mais inteligente."""
    print("\n--- PROMPT DE ANÁLISE (MOCK) ---")
    print(prompt)
    print("---------------------------------")
    
    # Extrai a pergunta do usuário e o valor total do prompt para dar uma resposta contextual
    pergunta_match = re.search(r'Pergunta: "([^"]+)"', prompt, re.IGNORECASE)
    pergunta_usuario = pergunta_match.group(1).lower() if pergunta_match else ""
    
    valor_total_match = re.search(r"Valor Total de VR Pago: ([\d\.\,]+)", prompt)
    valor_total_str = valor_total_match.group(1) if valor_total_match else "0.00"
    valor_total_float = float(valor_total_str.replace('.', '').replace(',', '.'))

    # Lógica de resposta baseada no contexto
    if "valor total" in pergunta_usuario or "custo" in pergunta_usuario:
        if valor_total_float > 0:
            return f"Análise simulada: O valor total de VR pago, conforme os dados, é de R$ {valor_total_str}."
        else:
            return "Análise simulada: O valor total pago foi de R$ 0.00. Isso ocorre porque os valores de VR diário não foram encontrados para os colaboradores, provavelmente devido a uma falha na correspondência entre o sindicato do funcionário e a base de valores."
    elif valor_total_float == 0:
         return "Análise simulada: Os dados indicam que nenhum valor de VR foi pago. Isso sugere um problema na vinculação dos dados de valor diário. Por favor, verifique se os sindicatos/estados estão corretos nas planilhas de origem."
    else:
        return "Análise simulada: O processamento foi concluído com sucesso. O custo total de VR foi significativo, com a maioria dos colaboradores recebendo o valor integral, conforme os dados."


def chamar_analista_ia(prompt):
    """Fachada para a chamada do analista de IA."""
    if USE_REAL_API:
        return chamar_analista_ia_real(prompt)
    else:
        return chamar_analista_ia_mock(prompt)

def carregar_dados_do_zip(zip_path):
    """Carrega todas as planilhas de entrada de um arquivo ZIP e normaliza as colunas."""
    print(f"Carregando dados do arquivo '{zip_path}'...")
    if not os.path.exists(zip_path):
        cwd = os.getcwd()
        print(f"\nERRO: Arquivo ZIP '{zip_path}' não encontrado!")
        print(f"O script está sendo executado no diretório: {cwd}")
        return None
    
    dataframes = {}
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            print("\nArquivos encontrados dentro do ZIP:")
            print(zf.namelist())
            print("-" * 20)
            
            for nome, caminho in ARQUIVOS_ENTRADA.items():
                if caminho not in zf.namelist():
                    print(f"\nERRO: Arquivo esperado '{caminho}' não foi encontrado dentro de '{zip_path}'!")
                    return None
                
                with zf.open(caminho) as f:
                    df = pd.read_excel(f)
                    dataframes[nome] = normalize_columns(df)
                print(f"'{caminho}' carregado e colunas normalizadas.")
        return dataframes
    except Exception as e:
        print(f"ERRO ao ler o arquivo ZIP: {e}")
        return None

def extrair_uf_sindicato(texto_sindicato):
    """Extrai a sigla do estado (UF) de um texto de sindicato usando regex."""
    if not isinstance(texto_sindicato, str):
        return None
    # Regex para encontrar uma sigla de estado brasileira de duas letras.
    match = re.search(r'\b(AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO)\b', texto_sindicato, re.IGNORECASE)
    if match:
        return match.group(1).lower() # Retorna a UF normalizada (minúscula)
    return None

def consolidar_e_tratar_base(dfs):
    """Consolida e trata a base de dados principal."""
    print("\nConsolidando e tratando a base de dados...")
    
    base_final = dfs["ativos"].copy()
    
    if not check_merge_keys(base_final, dfs["cadastral"], key="matricula", left_name="ATIVOS.xlsx", right_name="ADMISSÃO ABRIL.xlsx"): return None, None, None
    base_final = pd.merge(base_final, dfs["cadastral"], on="matricula", how="left", suffixes=('', '_cad'))
    
    # Coalesce cargo e titulo_do_cargo para ter uma coluna de cargo confiável
    base_final['cargo'] = base_final['cargo'].fillna(base_final['titulo_do_cargo'])

    possible_name_columns = ['nome_completo', 'nome_do_colaborador', 'colaborador', 'nome']
    found_name_col = False
    for col_name in possible_name_columns:
        if col_name in base_final.columns:
            base_final.rename(columns={col_name: 'nome'}, inplace=True)
            found_name_col = True
            break
    if not found_name_col:
        base_final['nome'] = 'Colaborador ' + base_final['matricula'].astype(str)

    if 'matricula' not in base_final.columns:
        print("\n--- ERRO CRÍTICO: 'Matrícula' não encontrada na base de ativos. ---")
        return None, None, None
    
    # --- LÓGICA DE EXTRAÇÃO E JUNÇÃO DE UF ---
    if 'sindicato' in base_final.columns:
        # Normaliza a coluna 'estado' na tabela de sindicatos para garantir a junção
        if 'estado' in dfs['sindicatos'].columns:
            # CORREÇÃO: Garante que a coluna é do tipo string antes de normalizar
            dfs['sindicatos']['estado'] = dfs['sindicatos']['estado'].astype(str).str.lower().str.strip()
            
            # Mapeamento manual de estados para UFs
            mapeamento_estado_uf = {
                'paraná': 'pr',
                'rio de janeiro': 'rj', 
                'rio grande do sul': 'rs',
                'são paulo': 'sp',
                'bahia': 'ba',
                'espírito santo': 'es'
            }
            
            # Adicionar coluna de UF baseada no mapeamento
            dfs['sindicatos']['uf'] = dfs['sindicatos']['estado'].map(mapeamento_estado_uf)
        
        base_final['sindicato_uf'] = base_final['sindicato'].apply(extrair_uf_sindicato)
        
        # --- ETAPA DE DIAGNÓSTICO ---
        ufs_encontradas = base_final['sindicato_uf'].dropna().unique().tolist()
        estados_disponiveis = []
        if 'uf' in dfs['sindicatos'].columns:
            estados_disponiveis = dfs['sindicatos']['uf'].dropna().unique().tolist()
        
        print("\n--- Verificação de Sindicato x Estado (Diagnóstico) ---")
        print(f"UFs extraídas dos nomes dos sindicatos: {sorted(ufs_encontradas)}")
        print(f"UFs disponíveis na base de valores: {sorted(estados_disponiveis)}")
        print("-------------------------------------------------------")
        # --- FIM DO DIAGNÓSTICO ---
        
        if not check_merge_keys(base_final, dfs["sindicatos"], key_left='sindicato_uf', key_right='uf', left_name="Base Consolidada", right_name="Base sindicato x valor.xlsx"): return None, None, None
        base_final = pd.merge(base_final, dfs["sindicatos"], left_on="sindicato_uf", right_on="uf", how="left")
    else:
        print("Alerta: Coluna 'sindicato' não encontrada na base de ativos. Não será possível atribuir valores de VR.")

    if not check_merge_keys(base_final, dfs["ferias"], key="matricula", left_name="Base Consolidada", right_name="FÉRIAS.xlsx"): return None, None, None
    base_final = pd.merge(base_final, dfs["ferias"], on="matricula", how="left", suffixes=('', '_ferias'))

    if not check_merge_keys(base_final, dfs["desligados"], key="matricula", left_name="Base Consolidada", right_name="DESLIGADOS.xlsx"): return None, None, None
    base_final = pd.merge(base_final, dfs["desligados"], on="matricula", how="left", suffixes=('', '_desl'))

    # Exclusões
    cargos_excluir = ['diretor', 'estagiario', 'aprendiz']
    ids_cargos_excluidos = base_final[base_final['cargo'].str.lower().isin(cargos_excluir)]['matricula'].tolist()

    ids_afastados = []
    if 'matricula' in dfs['afastamentos'].columns:
        ids_afastados = dfs['afastamentos']['matricula'].tolist()
    else:
        print("Alerta: Coluna 'matricula' não encontrada em AFASTAMENTOS.xlsx. Nenhum funcionário será excluído por este critério.")

    ids_exterior = []
    if 'matricula' in dfs['exterior'].columns:
        ids_exterior = dfs['exterior']['matricula'].tolist()
    else:
        print("Alerta: Coluna 'matricula' não encontrada em EXTERIOR.xlsx. Nenhum funcionário será excluído por este critério.")
    
    ids_a_excluir = set(ids_cargos_excluidos + ids_afastados + ids_exterior)
    
    base_elegivel = base_final[~base_final['matricula'].isin(ids_a_excluir)].copy()

    # Retorna as duas bases e os IDs para o relatório
    return base_final, base_elegivel, ids_a_excluir


def construir_prompt_colaborador(colaborador, feriados_str):
    """Constrói o prompt específico para um colaborador."""
    data_admissao = colaborador['admissao'].strftime('%d/%m/%Y') if pd.notna(colaborador.get('admissao')) else "N/A"
    data_desligamento = colaborador.get('data_desligamento')
    data_desligamento = data_desligamento.strftime('%d/%m/%Y') if pd.notna(data_desligamento) else "N/A"
    
    comunicado_desligamento = colaborador.get('comunicado_desligamento', "N/A")
    
    ferias_inicio = colaborador.get('data_inicio_ferias')
    ferias_inicio = ferias_inicio.strftime('%d/%m/%Y') if pd.notna(ferias_inicio) else "N/A"
    ferias_fim = colaborador.get('data_fim_ferias')
    ferias_fim = ferias_fim.strftime('%d/%m/%Y') if pd.notna(ferias_fim) else "N/A"
    
    valor_beneficio = colaborador.get('valor')
    
    prompt = f"""
    Você é um especialista de RH calculando o benefício de Vale Refeição (VR).
    Calcule os dias a pagar e o valor total do VR para o colaborador abaixo, seguindo estritamente as regras.

    Mês de Referência para Cálculo: {MES_REFERENCIA}/{ANO_REFERENCIA}

    Dados do Colaborador:
    - Matrícula: {colaborador['matricula']}
    - Data de Admissão: {data_admissao}
    - Valor Diário VR (Sindicato): {valor_beneficio}

    Dados de Ocorrências no Mês:
    - Desligamento: Data={data_desligamento}, Comunicado até dia 15={comunicado_desligamento}
    - Férias: Início={ferias_inicio}, Fim={ferias_fim}

    Regras:
    1. Considere dias úteis (seg-sex) para o mês {MES_REFERENCIA}/{ANO_REFERENCIA}.
    2. Feriados a desconsiderar: {feriados_str}.
    3. Admissão no mês: pagamento proporcional a partir da data de admissão.
    4. Férias: descontar dias úteis em férias.
    5. Desligamento: se comunicado até dia 15 ('OK'), dias a pagar = 0. Se não, pagamento proporcional até a data de desligamento.
    6. Valor total = dias_a_pagar * Valor Diário VR.

    Responda APENAS em formato JSON: {{"dias_a_pagar": <num>, "valor_total_vr": <float>, "justificativa": "<texto>"}}
    """
    return prompt

def iniciar_sessao_qa(final_df):
    """Inicia uma sessão interativa de perguntas e respostas sobre os dados finais."""
    print("\n--- Sessão de Análise Interativa com IA ---")
    print("Agora você pode fazer perguntas sobre os resultados.")

    resumo = f"""
    Resumo da Análise de VR:
    - Total de colaboradores na planilha final: {len(final_df)}
    - Custo Total para a Empresa (80%): {final_df['Custo Empresa (80%)'].sum():.2f}
    - Desconto Total dos Colaboradores (20%): {final_df['Desconto Colaborador (20%)'].sum():.2f}
    - Valor Total de VR Pago: {final_df['Valor Total VR'].sum():.2f}
    - Média de dias a pagar por colaborador: {final_df['Dias a Pagar'].mean():.2f}
    """
    amostra_dados = final_df.head().to_markdown()

    while True:
        try:
            pergunta = input("\nFaça uma pergunta sobre a análise (ou 'sair'): ")
            if pergunta.lower() in ['sair', 'exit', 'quit']:
                print("Encerrando a sessão de análise.")
                break
            if not pergunta: continue

            prompt_analise = f"""
            Você é um analista de dados de RH. Responda à pergunta com base nos dados.
            Contexto: {resumo}
            Amostra: {amostra_dados}
            Pergunta: "{pergunta}"
            """
            print("Enviando pergunta para a IA...")
            resposta = chamar_analista_ia(prompt_analise)
            print(f"\n--- Resposta da IA ---\n{resposta}\n----------------------")
        except (KeyboardInterrupt, EOFError):
            print("\nEncerrando a sessão de análise.")
            break

def main():
    parser = argparse.ArgumentParser(description="Automatiza o processo de cálculo de VR/VA.")
    parser.add_argument("arquivo_zip", nargs='?', default="dados_vr.zip", help="Caminho para o arquivo ZIP de dados.")
    args, _ = parser.parse_known_args()

    print("--- INICIANDO AUTOMAÇÃO DE COMPRA DE VR/VA ---")
    
    dataframes = carregar_dados_do_zip(args.arquivo_zip)
    if dataframes is None: return

    base_completa, base_elegivel, ids_excluidos = consolidar_e_tratar_base(dataframes)
    if base_completa is None:
        print("\nProcesso interrompido.")
        return
        
    # --- RELATÓRIO DE PRÉ-ANÁLISE ---
    print("\n" + "="*50)
    print("RELATÓRIO DE PRÉ-ANÁLISE DA BASE DE DADOS")
    print("="*50)
    print(f"Total de funcionários na base 'ATIVOS': {len(base_completa)}")
    print(f"Total de funcionários excluídos: {len(ids_excluidos)}")
    print(f"  - Por cargo (Diretor, Estagiário, Aprendiz), afastamento ou exterior.")
    print("-" * 20)
    print(f"Total de funcionários ELEGÍVEIS para cálculo: {len(base_elegivel)}")
    print("-" * 20)
    
    elegiveis_com_valor = base_elegivel['valor'].notna() & (base_elegivel['valor'] > 0)
    num_com_valor = elegiveis_com_valor.sum()
    num_sem_valor = len(base_elegivel) - num_com_valor
    
    print(f"Funcionários elegíveis COM valor de VR diário: {num_com_valor}")
    print(f"Funcionários elegíveis SEM valor de VR diário: {num_sem_valor}")
    print("  - (Estes não receberão valor. Verifique a base 'sindicato x valor').")
    
    estimativa_valor = 0
    if num_com_valor > 0:
        # Estimativa simples: 21 dias úteis * média do valor diário
        media_valor_diario = base_elegivel.loc[elegiveis_com_valor, 'valor'].mean()
        estimativa_valor = num_com_valor * 21 * media_valor_diario
        print(f"\nValor total ESTIMADO a ser pago: R$ {estimativa_valor:,.2f}")
        print(f"(Estimativa baseada em 21 dias e valor médio de R$ {media_valor_diario:.2f})")
        
    print("="*50)
    
    try:
        continuar = input("A análise preliminar parece correta? [S/n]: ").lower().strip()
        if continuar not in ['s', 'sim', '']:
            print("Processo abortado pelo usuário.")
            return
    except (KeyboardInterrupt, EOFError):
        print("\nProcesso abortado pelo usuário.")
        return

    feriados_df = dataframes["feriados"]
    if not feriados_df.empty:
        date_column_name = feriados_df.columns[0]
        feriados_df[date_column_name] = pd.to_datetime(feriados_df[date_column_name], errors='coerce')
        feriados_df.dropna(subset=[date_column_name], inplace=True)
        feriados_mes = feriados_df[feriados_df[date_column_name].dt.month == MES_REFERENCIA]
        feriados_str = ", ".join(feriados_mes[date_column_name].dt.strftime('%d/%m/%Y')) if not feriados_mes.empty else "Nenhum"
    else: feriados_str = "Nenhum"

    print(f"\nIniciando processamento de {len(base_elegivel)} colaboradores...")
    
    resultados_ia = []
    base_processar = base_elegivel[elegiveis_com_valor] # Processa apenas quem tem valor

    for index, colaborador in base_processar.iterrows():
        print(f"Processando Matrícula: {colaborador['matricula']}...")
        prompt = construir_prompt_colaborador(colaborador, feriados_str)
        resultado = chamar_modelo_ia(prompt)
        if resultado:
            resultado['matricula'] = colaborador['matricula']
            resultados_ia.append(resultado)
        else:
            resultados_ia.append({"matricula": colaborador['matricula'], "dias_a_pagar": 0, "valor_total_vr": 0.0, "justificativa": "ERRO: Falha na API."})

    resultados_df = pd.DataFrame(resultados_ia)
    
    # Lógica aprimorada para lidar com resultados vazios
    if resultados_df.empty:
        print("\nAlerta: Nenhum colaborador foi processado (provavelmente por falta de valor de VR diário).")
        final_df = base_elegivel.copy()
        final_df['dias_a_pagar'] = 0
        final_df['valor_total_vr'] = 0.0
        final_df['justificativa'] = "Não processado (sem valor diário)"
    else:
        # Junta os resultados de volta à base elegível
        final_df = pd.merge(base_elegivel, resultados_df, on='matricula', how='left')
        final_df[['dias_a_pagar', 'valor_total_vr']] = final_df[['dias_a_pagar', 'valor_total_vr']].fillna(0)
        final_df['justificativa'] = final_df['justificativa'].fillna("Não processado (sem valor diário)")

    final_df['Custo Empresa (80%)'] = final_df['valor_total_vr'] * 0.80
    final_df['Desconto Colaborador (20%)'] = final_df['valor_total_vr'] * 0.20
    
    output_cols = {
        'matricula': 'Matrícula', 'nome': 'Nome', 'sindicato': 'Sindicato',
        'dias_a_pagar': 'Dias a Pagar', 'valor_total_vr': 'Valor Total VR',
        'justificativa': 'Justificativa IA'
    }
    output_df = final_df[list(output_cols.keys()) + ['Custo Empresa (80%)', 'Desconto Colaborador (20%)']].rename(columns=output_cols)

    try:
        output_df.to_excel(ARQUIVO_SAIDA, index=False)
        print(f"\n--- PROCESSO CONCLUÍDO! ---")
        print(f"Arquivo final gerado em: '{ARQUIVO_SAIDA}'")
        iniciar_sessao_qa(output_df)
    except Exception as e:
        print(f"\nERRO ao salvar o arquivo final: {e}")

if __name__ == "__main__":
    main()

