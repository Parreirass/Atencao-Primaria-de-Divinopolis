from turtle import st

import pandas as pd
from sqlalchemy import create_engine, text
import time

engine = create_engine("postgresql://postgres:galodoido11@localhost:5432/atencao_basica_divinopolis")

# Dicionário de configuração para mapear CIDs e nomes de tabelas
AGRAVOS_CONFIG = {
    "DENGUE": {
        "tabela": "mv_dengue",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)A90($|\\|)' OR f.ds_filtro_cids ~ '(^|\\|)A91($|\\|)'",
        "cids_transacional": "c.nu_cid10 LIKE 'A90%%' OR c.nu_cid10 LIKE 'A91%%'", # <-- NOVA LINHA
        "proced": "'0202030764', '0202030772'",
        "busca": "dengue",
        "classificacao_sql": "CASE WHEN ds_filtro_cids LIKE '%%A91%%' THEN 'Dengue Grave' ELSE 'Dengue Clássica' END"
    },
    "COVID": {
        "tabela": "mv_covid",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)B342($|\\|)' OR f.ds_filtro_cids ~ '(^|\\|)U07($|\\|)'",
        "proced": "'0202031442', '0202031469'",
        "busca": "covid|sars-cov",
        "classificacao_sql": "'COVID-19'"
    },
    "FEBRE_MACULOSA": {
        "tabela": "mv_febre",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)A770($|\\|)'",
        "proced": "'0202030918'",
        "busca": "maculosa|rickettsia",
        "classificacao_sql": "'Febre Maculosa'"
    },
    "HEPATITES": {
        "tabela": "mv_hepatites",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)B1[5-9]($|\\|)'",
        "proced": "'0202030632', '0202030373', '0202030640'",
        "busca": "hepatite",
        "classificacao_sql": "CASE WHEN ds_filtro_cids LIKE '%%B15%%' THEN 'Hepatite A' WHEN ds_filtro_cids LIKE '%%B16%%' OR ds_filtro_cids LIKE '%%B180%%' THEN 'Hepatite B' WHEN ds_filtro_cids LIKE '%%B171%%' OR ds_filtro_cids LIKE '%%B182%%' THEN 'Hepatite C' ELSE 'Hepatite (Outras)' END"
    },
    "HIV_AIDS": {
        "tabela": "mv_hiv",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)B2[0-4]($|\\|)' OR f.ds_filtro_cids ~ '(^|\\|)Z21($|\\|)'",
        "proced": "'0202030306', '0214010040'",
        "busca": "hiv|aids",
        "classificacao_sql": "CASE WHEN ds_filtro_cids LIKE '%%Z21%%' THEN 'HIV Positivo (Assintomático)' ELSE 'AIDS (Doença pelo HIV)' END"
    },
    "INTOXICACAO_EXOGENA": {
        "tabela": "mv_intox",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)T[3-6][0-9]($|\\|)' OR f.ds_filtro_cids ~ '(^|\\|)X4[0-9]($|\\|)'",
        "proced": "''",
        "busca": "intoxicacao|envenenamento",
        "classificacao_sql": "'Intoxicação Exógena'"
    },
    "MONKEYPOX": {
        "tabela": "mv_monkeypox",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)B04($|\\|)'",
        "proced": "''",
        "busca": "monkeypox|mpox",
        "classificacao_sql": "'Monkeypox - Mpox'"
    },
    "SIFILIS": {
        "tabela": "mv_sifilis",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)A5[0-3]($|\\|)'",
        "proced": "'0202031175', '0202030586'",
        "busca": "sifilis|vdrl",
        "classificacao_sql": "CASE WHEN ds_filtro_cids LIKE '%%A50%%' THEN 'Sífilis Congênita' ELSE 'Sífilis Adquirida' END"
    },
    "TUBERCULOSE": {
        "tabela": "mv_tuberculose",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)A1[5-9]($|\\|)'",
        "proced": "'0202030047', '0202080060'",
        "busca": "tuberculose|baaf",
        "classificacao_sql": "'Tuberculose'"
    },
    "VIOLENCIA": {
        "tabela": "mv_violencia",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)X8[5-9]($|\\|)' OR f.ds_filtro_cids ~ '(^|\\|)X9[0-9]($|\\|)' OR f.ds_filtro_cids ~ '(^|\\|)Y0[0-9]($|\\|)'",
        "proced": "''",
        "busca": "violencia|agressao",
        "classificacao_sql": "'Violência/Agressão'"
    },
    "ANIMAIS_PECONHENTOS": {
        "tabela": "mv_peconhentos",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)X2[0-9]($|\\|)'",
        "proced": "''",
        "busca": "escorpiao|cobra|aranha|peconhento",
        "classificacao_sql": "'Acidente c/ Animal Peçonhento'"
    },
    "TRANSITO": {
        "tabela": "mv_transito",
        "cids": "f.ds_filtro_cids ~ '(^|\\|)V[0-9]($|\\|)'",
        "proced": "''",
        "busca": "acidente de transito|atropelamento|colisao",
        "classificacao_sql": "'Acidente de Trânsito'"
    }
}

def criar_sql_view(nome_view, config):
    """Gera o SQL para uma view específica com todas as colunas necessárias, corrigindo a classificação de exames."""
    return f"""
    CREATE MATERIALIZED VIEW IF NOT EXISTS {nome_view} AS
    WITH consolidado AS (
        SELECT 
            f.dt_inicial_atendimento::date AS data,
            u.no_unidade_saude AS nome_unidade,
            f.nu_cpf_cidadao AS cpf,
            f.co_dim_sexo,
            f.dt_nascimento,
            f.ds_filtro_cids,
            f.ds_filtro_ciaps,
            f.st_encaminhamento_urgencia AS hospitalizacao,
            f.nu_temperatura AS temperatura
        FROM tb_fat_atendimento_individual f
        LEFT JOIN tb_dim_unidade_saude u ON f.co_dim_unidade_saude_1 = u.co_seq_dim_unidade_saude
        WHERE {config['cids']}
        
        UNION ALL
        
        SELECT 
            f_pai.dt_inicial_atendimento::date AS data,
            u.no_unidade_saude AS nome_unidade,
            p.nu_cpf_cidadao AS cpf,
            f_pai.co_dim_sexo,
            f_pai.dt_nascimento,
            f_pai.ds_filtro_cids,
            f_pai.ds_filtro_ciaps,
            0 AS hospitalizacao,
            NULL AS temperatura
        FROM tb_fat_atd_ind_problemas p
        JOIN tb_fat_atendimento_individual f_pai ON p.co_fat_atd_ind = f_pai.co_seq_fat_atd_ind
        LEFT JOIN tb_dim_unidade_saude u ON f_pai.co_dim_unidade_saude_1 = u.co_seq_dim_unidade_saude
        WHERE {config['cids'].replace('f.', 'f_pai.')}

        UNION ALL

        SELECT 
            pr.dt_inicial_atendimento::date AS data,
            u.no_unidade_saude AS nome_unidade,
            pr.nu_cpf_cidadao AS cpf,
            pr.co_dim_sexo,
            pr.dt_nascimento,
            'Suspeita/Exame' AS ds_filtro_cids,
            NULL AS ds_filtro_ciaps,
            0 AS hospitalizacao,
            pr.nu_temperatura AS temperatura
        FROM tb_fat_proced_atend pr
        LEFT JOIN tb_dim_unidade_saude u ON pr.co_dim_unidade_saude = u.co_seq_dim_unidade_saude
        WHERE pr.ds_filtro_procedimento ~* '{config['busca']}'
           OR pr.co_fat_procedimento IN (
               SELECT co_seq_dim_procedimento FROM tb_dim_procedimento 
               WHERE co_proced IN ({config['proced']})
           )
    )
    SELECT 
        *, 
        EXTRACT(YEAR FROM data)::int AS ano,
        CASE WHEN co_dim_sexo = 1 THEN 'Masculino' ELSE 'Feminino' END AS sexo,
        
        -- CORREÇÃO VITAL: Impede que o exame vire "Dengue Clássica"
        CASE 
            WHEN ds_filtro_cids = 'Suspeita/Exame' THEN 'Suspeita/Exame'
            ELSE ({config['classificacao_sql']})
        END AS classificacao,
        
        CASE 
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) < 1 THEN '00 a <1'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 1 AND 4 THEN '01 a 04'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 5 AND 9 THEN '05 a 09'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 10 AND 14 THEN '10 a 14'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 15 AND 19 THEN '15 a 19'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 20 AND 29 THEN '20 a 29'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 30 AND 39 THEN '30 a 39'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 40 AND 49 THEN '40 a 49'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 50 AND 59 THEN '50 a 59'
            ELSE '60 anos ou mais'
        END AS faixa_etaria
    FROM consolidado;
    """

def inicializar_todas_as_views(engine):
    """Recria ou atualiza todas as views principais e auxiliares do portal de uma vez."""
    with engine.connect() as conn:
        for agravo, cfg in AGRAVOS_CONFIG.items():
            nome_view = cfg['tabela']
            
            # 1. View Principal (A que você já tinha)
            conn.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {nome_view} CASCADE;"))
            conn.execute(text(criar_sql_view(nome_view, cfg)))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS idx_{nome_view}_ano ON {nome_view} (ano);"))
            
            # Só cria as auxiliares se tivermos mapeado o CID Transacional (ex: Dengue)
            if 'cids_transacional' in cfg:
                # 2. View de Sintomas Reais
                conn.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {nome_view}_sintomas CASCADE;"))
                conn.execute(text(criar_view_sintomas_reais(nome_view, cfg)))
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS idx_{nome_view}_sint_ano ON {nome_view}_sintomas (ano);"))
                
                # 3. View de Exames Reais
                conn.execute(text(f"DROP MATERIALIZED VIEW IF EXISTS {nome_view}_exames CASCADE;"))
                conn.execute(text(criar_view_exames_reais(nome_view, cfg)))
                conn.execute(text(f"CREATE INDEX IF NOT EXISTS idx_{nome_view}_exam_ano ON {nome_view}_exames (ano);"))
                
        conn.commit()

def views_existem(engine):
    """Verifica se as tabelas necessárias já foram criadas no banco."""
    query = """
        SELECT count(*) 
        FROM pg_matviews 
        WHERE matviewname IN ('mv_dengue', 'mv_covid', 'mv_febre', 'mv_transito')
    """
    with engine.connect() as conn:
        result = conn.execute(text(query)).scalar()
        return result == 4  # Retorna True se as 4 views existirem

def get_dados_agravo(engine, agravo_nome, anos=None):
    chave = agravo_nome.replace(" ", "_").replace("-", "_").upper()
    tabela = AGRAVOS_CONFIG[chave]['tabela']
    
    query = f"SELECT * FROM {tabela}"
    if anos:
        query += f" WHERE ano IN ({','.join(map(str, anos))})"
    
    # ATENÇÃO AQUI: ADICIONAR ds_filtro_ciaps NO FINAL DA LISTA
    colunas_esperadas = [
        'data', 'ano', 'nome_unidade', 'cpf', 'sexo', 
        'faixa_etaria', 'classificacao', 'hospitalizacao', 'temperatura', 'ds_filtro_ciaps'
    ]
    
    try:
        inicio = time.time()
        df = pd.read_sql(text(query), engine)
        
        if df.empty:
            return pd.DataFrame(columns=colunas_esperadas), 0
            
        return df, round(time.time() - inicio, 2)
    except Exception:
        return pd.DataFrame(columns=colunas_esperadas), 0

def inicializar_base_dengue(engine):
    """
    Consolida Atendimentos, Problemas e Procedimentos (Exames).
    Adicionado suporte a extração de Sintomas (CIAP-2).
    """
    sql_view = """
    CREATE MATERIALIZED VIEW IF NOT EXISTS mv_dengue_full AS
    WITH consolidado AS (
        -- 1. REGISTROS CLÍNICOS
        SELECT 
            f.dt_inicial_atendimento::date AS data,
            u.no_unidade_saude AS nome_unidade,
            f.nu_cpf_cidadao AS cpf,
            f.co_dim_sexo,
            f.dt_nascimento,
            f.ds_filtro_cids,
            f.ds_filtro_ciaps, -- NOVA COLUNA DE SINTOMAS
            f.st_encaminhamento_urgencia AS hospitalizacao,
            f.nu_temperatura AS temperatura
        FROM tb_fat_atendimento_individual f
        LEFT JOIN tb_dim_unidade_saude u ON f.co_dim_unidade_saude_1 = u.co_seq_dim_unidade_saude
        WHERE f.ds_filtro_cids ~ '(^|\|)A90($|\|)' OR f.ds_filtro_cids ~ '(^|\|)A91($|\|)'

        UNION ALL

        -- 2. LISTA DE PROBLEMAS
        SELECT 
            f_pai.dt_inicial_atendimento::date AS data,
            u.no_unidade_saude AS nome_unidade,
            p.nu_cpf_cidadao AS cpf,
            f_pai.co_dim_sexo,
            f_pai.dt_nascimento,
            f_pai.ds_filtro_cids,
            f_pai.ds_filtro_ciaps, -- NOVA COLUNA DE SINTOMAS
            0 AS hospitalizacao,
            NULL AS temperatura
        FROM tb_fat_atd_ind_problemas p
        JOIN tb_fat_atendimento_individual f_pai ON p.co_fat_atd_ind = f_pai.co_seq_fat_atd_ind
        LEFT JOIN tb_dim_unidade_saude u ON f_pai.co_dim_unidade_saude_1 = u.co_seq_dim_unidade_saude
        WHERE f_pai.ds_filtro_cids ~ '(^|\|)A90($|\|)' OR f_pai.ds_filtro_cids ~ '(^|\|)A91($|\|)'

        UNION ALL

        -- 3. PROCEDIMENTOS / EXAMES
        SELECT 
            pr.dt_inicial_atendimento::date AS data,
            u.no_unidade_saude AS nome_unidade,
            pr.nu_cpf_cidadao AS cpf,
            pr.co_dim_sexo,
            pr.dt_nascimento,
            'Suspeita/Exame' AS ds_filtro_cids,
            NULL AS ds_filtro_ciaps, -- EXAMES NÃO POSSUEM CIAP DIRETO AQUI
            0 AS hospitalizacao,
            pr.nu_temperatura AS temperatura
        FROM tb_fat_proced_atend pr
        LEFT JOIN tb_dim_unidade_saude u ON pr.co_dim_unidade_saude = u.co_seq_dim_unidade_saude
        WHERE pr.ds_filtro_procedimento ~* 'dengue' 
           OR pr.co_fat_procedimento IN (
               SELECT co_seq_dim_procedimento FROM tb_dim_procedimento 
               WHERE co_proced IN ('0202030764', '0202030772')
           )
    )
    SELECT 
        data,
        EXTRACT(YEAR FROM data)::int AS ano,
        nome_unidade,
        cpf,
        CASE WHEN co_dim_sexo = 1 THEN 'Masculino' ELSE 'Feminino' END AS sexo,
        CASE 
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) < 1 THEN '00 a <1'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 1 AND 4 THEN '01 a 04'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 5 AND 9 THEN '05 a 09'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 10 AND 14 THEN '10 a 14'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 15 AND 19 THEN '15 a 19'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 20 AND 29 THEN '20 a 29'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 30 AND 39 THEN '30 a 39'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 40 AND 49 THEN '40 a 49'
            WHEN EXTRACT(YEAR FROM age(data, dt_nascimento)) BETWEEN 50 AND 59 THEN '50 a 59'
            ELSE '60 anos ou mais'
        END AS faixa_etaria,
        CASE 
            WHEN ds_filtro_cids LIKE '%%A91%%' THEN 'Dengue Grave'
            WHEN ds_filtro_cids LIKE '%%A90%%' THEN 'Dengue Clássica'
            ELSE 'Suspeita Notificada'
        END AS classificacao,
        ds_filtro_ciaps, -- EXPOSTO PARA O PANDAS
        hospitalizacao,
        temperatura
    FROM consolidado;
    """
    with engine.connect() as conn:
        conn.execute(text("DROP MATERIALIZED VIEW IF EXISTS mv_dengue_full CASCADE;"))
        conn.execute(text(sql_view))
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_dengue_ano ON mv_dengue_full (ano);"))
        conn.commit()

def query_com_timer(query_name, sql_query, engine):
    inicio = time.time()
    df = pd.read_sql(text(sql_query), engine)
    tempo = round(time.time() - inicio, 2)
    return df, tempo

def get_dados_filtrados(engine, anos=None):
    query = "SELECT * FROM mv_dengue_full"
    if anos:
        query += f" WHERE ano IN ({','.join(map(str, anos))})"
    return query_com_timer("Carga de Dados", query, engine)

def exibir_view(engine):
    df = pd.read_sql("SELECT * FROM mv_dengue_full", engine)
    #st.dataframe(df)
    return df

def get_resumo_unidades_completo(engine, tabela_nome, anos=None):
    """Agora aceita o nome da tabela dinamicamente."""
    filtro_ano = ""
    if anos:
        filtro_ano = f"WHERE ano IN ({','.join(map(str, anos))})"
    
    sql = f"""
    SELECT 
        u.no_unidade_saude AS "Unidade",
        u.no_bairro AS "Bairro",
        COUNT(m.cpf) AS "Casos"
    FROM tb_dim_unidade_saude u
    LEFT JOIN (
        SELECT nome_unidade, cpf FROM {tabela_nome} {filtro_ano}
    ) m ON u.no_unidade_saude = m.nome_unidade
    WHERE u.st_registro_valido = 1
    GROUP BY u.no_unidade_saude, u.no_bairro
    ORDER BY "Casos" DESC;
    """
    return query_com_timer("Resumo Unidades", sql, engine)

def get_resumo_bairros(engine, tabela_nome, anos=None):
    """Agora aceita o nome da tabela dinamicamente."""
    filtro_ano = ""
    if anos:
        filtro_ano = f"AND ano IN ({','.join(map(str, anos))})"
        
    sql = f"""
    SELECT 
        u.no_bairro AS "Bairro",
        COUNT(m.cpf) AS "Confirmados"
    FROM tb_dim_unidade_saude u
    JOIN {tabela_nome} m ON u.no_unidade_saude = m.nome_unidade
    WHERE u.st_registro_valido = 1 
      AND u.no_bairro IS NOT NULL
      {filtro_ano}
    GROUP BY u.no_bairro
    ORDER BY "Confirmados" DESC;
    """
    return query_com_timer("Resumo Bairros", sql, engine)

def criar_view_sintomas_reais(nome_view_base, config):
    """
    Cria uma vista materializada dedicada aos sintomas (CIAP-2) reais extraídos da evolução clínica.
    (Versão otimizada sem dependência de tabelas dimensionais de unidade).
    """
    nome_view_sintomas = f"{nome_view_base}_sintomas"
    filtro_cid = config.get('cids_transacional', "1=2") # Falha segura se não configurado
    
    return f"""
    CREATE MATERIALIZED VIEW IF NOT EXISTS {nome_view_sintomas} AS
    SELECT 
        a.dt_inicio::date AS data,
        EXTRACT(YEAR FROM a.dt_inicio)::int AS ano,
        ciap.co_ciap AS codigo_ciap,
        ciap.ds_ciap AS nome_sintoma,
        c.nu_cid10 AS cid_associado
    FROM tb_atend_prof a
    JOIN rl_evolucao_avaliacao_ciap_cid rel ON a.co_seq_atend_prof = rel.co_atend_prof
    JOIN tb_ciap ciap ON rel.co_ciap = ciap.co_seq_ciap
    JOIN tb_cid10 c ON rel.co_cid10 = c.co_cid10
    WHERE {filtro_cid};
    """

def criar_view_exames_reais(nome_view_base, config):
    """
    Cria uma vista materializada dedicada aos resultados laboratoriais reais,
    incluindo o co_proced para segmentação por tipo de exame (Sorologia, NS1, PCR).
    """
    nome_view_exames = f"{nome_view_base}_exames"
    filtro_cid = config.get('cids_transacional', "1=2")
    
    return f"""
    CREATE MATERIALIZED VIEW IF NOT EXISTS {nome_view_exames} AS
    SELECT 
        req.dt_requisicao::date AS data_solicitacao,
        EXTRACT(YEAR FROM req.dt_requisicao)::int AS ano,
        c.nu_cid10 AS cid_motivo,
        ex_req.co_proced AS co_proced,
        ex_req.ds_resultado AS resultado_exame,
        ex_req.dt_resultado AS data_resultado
    FROM tb_requisicao_exame req
    JOIN tb_cid10 c ON req.co_cid10 = c.co_cid10
    JOIN tb_exame_requisitado ex_req ON req.co_seq_requisicao_exame = ex_req.co_requisicao_exame
    WHERE {filtro_cid}
      AND ex_req.ds_resultado IS NOT NULL;
    """

def get_sintomas_reais(engine, agravo_nome, anos=None):
    """Busca os sintomas reais anotados na evolucao clinica."""
    chave = agravo_nome.replace(" ", "_").replace("-", "_").upper()
    tabela = f"{AGRAVOS_CONFIG[chave]['tabela']}_sintomas"
    
    query = f"SELECT * FROM {tabela}"
    if anos:
        query += f" WHERE ano IN ({','.join(map(str, anos))})"
        
    try:
        return pd.read_sql(text(query), engine)
    except Exception:
        return pd.DataFrame(columns=['data', 'ano', 'codigo_ciap', 'nome_sintoma', 'cid_associado'])

def get_exames_reais(engine, agravo_nome, anos=None):
    """Busca as requisições e os resultados reais dos exames laboratoriais."""
    chave = agravo_nome.replace(" ", "_").replace("-", "_").upper()
    tabela = f"{AGRAVOS_CONFIG[chave]['tabela']}_exames"
    
    query = f"SELECT * FROM {tabela}"
    if anos:
        query += f" WHERE ano IN ({','.join(map(str, anos))})"
        
    try:
        return pd.read_sql(text(query), engine)
    except Exception:
        return pd.DataFrame(columns=['data_solicitacao', 'ano', 'cid_motivo', 'co_proced', 'resultado_exame', 'data_resultado'])