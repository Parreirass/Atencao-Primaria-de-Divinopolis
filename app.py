import streamlit as st
import pandas as pd
import plotly.express as px
import database as db
from datetime import datetime
from sqlalchemy import create_engine
import time

st.set_page_config(page_title="Fiscalizador Dengue Divinópolis", layout="wide")
engine = create_engine("postgresql://postgres:galodoido11@localhost:5432/atencao_basica_divinopolis")

# --- AUTO-INICIALIZAÇÃO (A correção está aqui) ---
if not db.views_existem(engine):
    with st.spinner("🛠️ Primeira execução detectada. Criando bases epidemiológicas (18GB)..."):
        db.inicializar_todas_as_views(engine)
        st.success("Bases criadas com sucesso!")

# --- SIDEBAR ---
with st.sidebar:
    st.title("Configurações")
    anos_sel = st.multiselect("Anos", options=[2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026])
    
    st.divider()
    if st.button("🔄 Sincronizar Todas as Bases"):
        with st.status("Processando 18GB e gerando MatViews...", expanded=True) as s:
            inicio = time.time() # ⏱️ Inicia o cronômetro
            
            db.inicializar_todas_as_views(engine)
            
            fim = time.time() # ⏱️ Para o cronômetro
            tempo_decorrido = fim - inicio
            minutos = int(tempo_decorrido // 60)
            segundos = tempo_decorrido % 60
            texto_tempo = f"{minutos}m {segundos:.1f}s" if minutos > 0 else f"{segundos:.1f}s"
            
            s.update(label=f"Bases atualizadas em {texto_tempo}!", state="complete")
            time.sleep(2) # Pequena pausa para o usuário conseguir ler a mensagem de sucesso
            st.rerun()

# --- CARREGAMENTO ---
with st.spinner("⏳ Consultando dados epidemiológicos..."):
    df, tempo_exec = db.get_dados_filtrados(engine, anos_sel)

st.toast(f"Consulta finalizada em {tempo_exec}s")
print(f"\n✅ [LOG DO SISTEMA] Sincronização das MatViews concluída em {tempo_exec}!")

# --- ESTILO ---
st.markdown("""
    <style>
    .main { background-color: #fdf5e6; }
    [data-testid="stMetric"] { background-color: #ffffff; border: 2px solid #800000; border-radius: 8px; }
    div.stButton > button { background-color: #ff4b11; color: white; border: none; }
    </style>
""", unsafe_allow_html=True)

# --- HEADER E SELEÇÃO ---
st.title("🛡️ PORTAL DE VIGILÂNCIA EPIDEMIOLÓGICA")

# Lista exata conforme o que desenhaste na imagem
opcoes_analise = [
    "DENGUE", "COVID", "FEBRE MACULOSA", "HEPATITES", 
    "HIV/AIDS", "INTOXICAÇÃO EXÓGENA", "MONKEYPOX - MPOX", 
    "SÍFILIS", "TUBERCULOSE", "VIOLÊNCIA", 
    "ANIMAIS PEÇONHENTOS", "ACIDENTES DE TRÂNSITO"
]

# Usando selectbox para manter o visual limpo, ou radio se preferires
opcao = st.selectbox("Selecione o Agravo para Análise:", options=opcoes_analise)

# --- LÓGICA DE MAPEAMENTO PARA O DICIONÁRIO ---
# Precisas de converter o nome do botão na chave exata do AGRAVOS_CONFIG
chave_agravo = opcao.replace(" - MPOX", "").replace("ACIDENTES DE ", "").replace("ANIMAIS ", "").replace("/", "_").replace(" ", "_").upper()

# Ajuste específico para nomes que mudam muito:
if "COVID" in chave_agravo: chave_agravo = "COVID"
if "SÍFILIS" in chave_agravo: chave_agravo = "SIFILIS"
if "INTOXICAÇÃO" in chave_agravo: chave_agravo = "INTOXICACAO_EXOGENA"
if "VIOLÊNCIA" in chave_agravo: chave_agravo = "VIOLENCIA"

tabela_atual = db.AGRAVOS_CONFIG[chave_agravo]['tabela']

# --- CARREGAMENTO ---
df, tempo = db.get_dados_agravo(engine, opcao, anos_sel)

if df.empty:
    st.warning(f"Nenhum dado encontrado para {opcao} nos anos selecionados. Tente clicar em 'Sincronizar Base'.")
else:
    st.caption(f"Análise de **{opcao}** | {len(df)} registros encontrados em {tempo}s")
    # ... aqui seguem as suas abas (DADOS GERAIS, UNIDADES, etc)

# --- ABAS ---
abas = ["DADOS GERAIS", "LINHA DO TEMPO", "CASOS", "SINTOMAS", "EXAMES", "BAIRROS", "UNIDADES"]
tabs = st.tabs(abas)

with tabs[0]: # DADOS GERAIS
    k1, k2, k3 = st.columns(3)
    
    # Validação para evitar erro se não houver dados no ano selecionado
    total_casos = len(df)
    internacoes = len(df[df['hospitalizacao'] == 1]) if not df.empty and 'hospitalizacao' in df.columns else 0
    
    k1.metric("Casos Identificados", total_casos)
    k2.metric("Internações (PEC)", internacoes)

    # Lógica dinâmica para a terceira métrica (KPI 3) baseada no agravo escolhido
    if not df.empty and 'classificacao' in df.columns:
        if opcao == "DENGUE":
            graves = len(df[df['classificacao'] == 'Dengue Grave'])
            k3.metric("Casos Graves (A91)", graves)
        elif opcao == "SÍFILIS":
            congenita = len(df[df['classificacao'] == 'Sífilis Congênita'])
            k3.metric("Sífilis Congênita", congenita)
        elif opcao == "HEPATITES":
            hep_c = len(df[df['classificacao'] == 'Hepatite C'])
            k3.metric("Hepatite C", hep_c)
        else:
            # Para as demais doenças, conta quantos são confirmados (não apenas suspeita)
            confirmados = len(df[df['classificacao'] != 'Suspeita Notificada'])
            k3.metric("Casos Confirmados", confirmados)
    else:
        k3.metric("Sem classificação", 0)

    st.divider()
    
    # Só tenta desenhar os gráficos e tabelas se o DataFrame não estiver vazio
    if not df.empty:
        g1, g2 = st.columns(2)
        with g1:
            st.subheader("Distribuição por Sexo")
            fig_sexo = px.pie(df, names='sexo', hole=0.5, color_discrete_map={'Feminino': '#800000', 'Masculino': '#3498db'})
            st.plotly_chart(fig_sexo, use_container_width=True)
            
        with g2:
            st.subheader("Faixa Etária")
            ordem = ['00 a <1', '01 a 04', '05 a 09', '10 a 14', '15 a 19', '20 a 29', '30 a 39', '40 a 49', '50 a 59', '60 anos ou mais']
            count_idade = df['faixa_etaria'].value_counts().reindex(ordem).fillna(0).reset_index()
            fig_idade = px.bar(count_idade, x='count', y='faixa_etaria', orientation='h', color_discrete_sequence=['#ff4b11'])
            st.plotly_chart(fig_idade, use_container_width=True)

        st.subheader("📋 Resumo de Ocorrências Recentes")
        
        # Filtra a tabela para garantir que as colunas existam, evitando KeyError
        colunas_desejadas = ['data', 'nome_unidade', 'classificacao', 'sexo', 'faixa_etaria']
        colunas_reais = [col for col in colunas_desejadas if col in df.columns]
        
        st.dataframe(df[colunas_reais].sort_values('data', ascending=False), use_container_width=True)
    else:
        st.info(f"Nenhum registro encontrado para {opcao} nos anos filtrados.")

with tabs[1]: # LINHA DO TEMPO
    st.subheader("📈 Notificações no Tempo")
    df_tempo = df.groupby('data').size().reset_index(name='total')
    fig_line = px.line(df_tempo, x='data', y='total', title="Casos Identificados")
    fig_line.update_traces(line_color='#800000')
    st.plotly_chart(fig_line, use_container_width=True)

with tabs[2]: # CASOS
    st.subheader("📊 Classificação dos Casos Confirmados")
    
    if not df.empty and 'classificacao' in df.columns:
        contagem_classificacao = df['classificacao'].value_counts().reset_index()
        contagem_classificacao.columns = ['Classificação', 'Total']
        
        total_geral = contagem_classificacao['Total'].sum()
        contagem_classificacao['Percentual (%)'] = (contagem_classificacao['Total'] / total_geral) * 100
        
        c1, c2 = st.columns([1, 2])
        
        with c1:
            st.markdown("### Resumo Numérico")
            st.dataframe(contagem_classificacao[['Classificação', 'Total']], use_container_width=True, hide_index=True)
            
        with c2:
            fig_casos = px.bar(
                contagem_classificacao, 
                x='Percentual (%)', 
                y='Classificação', 
                orientation='h',
                text=contagem_classificacao['Percentual (%)'].apply(lambda x: f'{x:.2f}%'),
                color_discrete_sequence=['#2c5b6b'],
                title="Percentuais dos Casos em Relação ao Total"
            )
            fig_casos.update_layout(
                yaxis={'categoryorder':'total ascending'},
                xaxis_title="",
                yaxis_title="",
                showlegend=False # <-- ADICIONE ESTA LINHA AQUI
            )
            st.plotly_chart(fig_casos, use_container_width=True)
    else:
        st.info("Dados de classificação indisponíveis para este filtro.")

with tabs[3]: # SINTOMAS - PADRÃO SINAN + FILTROS INTERATIVOS
    st.subheader("🤒 Perfil Sintomatológico e Sinais Clínicos")
    
    # Busca os dados reais de sintomas no back-end
    df_sint_reais = db.get_sintomas_reais(engine, opcao, anos_sel)
    
    if not df_sint_reais.empty and not df.empty:
        total_pacientes = len(df) # Mantemos o percentual baseado no total de infectados
        
        # 1. Função de Mapeamento Completo CIAP-2 -> SINAN (Atualizado com Tabela Oficial)
        def classificar_sintoma(row):
            ciap = str(row['codigo_ciap']).upper()
            nome = str(row['nome_sintoma']).upper()
            
            # SINAIS DE CHOQUE (Vermelho)
            if any(x in ciap for x in ['K04', 'K01']) or any(x in nome for x in ['HIPOTENSÃO', 'PRESSÃO BAIXA', 'PULSO', 'FRIO', 'CHOQUE', 'CAPILAR']):
                if 'HIPO' in nome or 'K04' in ciap or 'CHOQUE' in nome: return 'Hipotensão/Choque', 'Choque'
                if 'PULSO' in nome or 'K01' in ciap: return 'Pulso fino e rápido', 'Choque'
                if 'CAPILAR' in nome: return 'Enchimento capilar lento', 'Choque'
                return 'Extremidades frias', 'Choque'
                
            # SINAIS DE ALARME (Laranja)
            elif any(x in ciap for x in ['D01', 'D02', 'D10', 'A04', 'A10', 'B04']) or any(x in nome for x in ['ABDOMINAL', 'VÔMITO', 'LETARGIA', 'IRRITABILIDADE', 'HEPATOMEGALIA', 'SANGRAMENTO', 'HEMORRAGIA']):
                if 'ABDOMINAL' in nome or 'D01' in ciap or 'D02' in ciap: return 'Dor abdominal intensa', 'Alarme'
                if 'VÔMITO' in nome or 'D10' in ciap: return 'Vômitos persistentes', 'Alarme'
                if 'SANGRAMENTO' in nome or 'HEMORRAGIA' in nome or 'A10' in ciap: return 'Sangramento de mucosas', 'Alarme'
                if 'LETARGIA' in nome or 'IRRITABILIDADE' in nome or 'A04' in ciap: return 'Letargia/irritabilidade', 'Alarme'
                if 'HEPATOMEGALIA' in nome: return 'Hepatomegalia dolorosa', 'Alarme'
                return 'Acúmulo de líquidos', 'Alarme'
                
            # SINTOMAS GERAIS (Azul)
            elif 'A03' in ciap or 'FEBRE' in nome: return 'Febre', 'Gerais'
            elif 'N01' in ciap or 'CEFALEIA' in nome or 'CABEÇA' in nome: return 'Cefaleia', 'Gerais'
            elif 'L18' in ciap or 'MIALGIA' in nome or 'MUSCULAR' in nome: return 'Mialgia', 'Gerais'
            elif 'D05' in ciap or 'NÁUSEA' in nome or 'ENJOO' in nome: return 'Náusea', 'Gerais'
            elif 'L02' in ciap or 'COSTAS' in nome: return 'Dor nas costas', 'Gerais'
            elif 'L20' in ciap or 'L08' in ciap or 'ARTICULAR' in nome or 'ARTRALGIA' in nome: return 'Artralgia', 'Gerais'
            elif 'S51' in ciap or 'EXANTEMA' in nome or 'MANCHA' in nome or 'ERUPÇÃO' in nome: return 'Exantema', 'Gerais'
            elif 'F01' in ciap or 'RETRO-ORBITAL' in nome or 'OLHO' in nome: return 'Dor retro-orbital', 'Gerais'
            elif 'A01' in ciap or 'A04' in ciap or 'DOR' in nome or 'CANSAÇO' in nome or 'FADIGA' in nome: return 'Dor/Cansaço Geral', 'Gerais'
            
            return None, None

        # Aplica a regra na base e limpa o lixo
        df_sint_reais[['Sintoma_SINAN', 'Categoria_SINAN']] = df_sint_reais.apply(classificar_sintoma, axis=1, result_type='expand')
        df_sint_filtrado = df_sint_reais.dropna(subset=['Categoria_SINAN']).copy()
        
        # =========================================================
        # 2. NOVA SEÇÃO DE FILTROS INTERATIVOS (Conforme Imagem)
        # =========================================================
        st.markdown("##### 🔍 Filtros Específicos por Tipo de Sintoma")
        f_col1, f_col2, f_col3 = st.columns(3)
        
        opts_gerais = sorted(df_sint_filtrado[df_sint_filtrado['Categoria_SINAN'] == 'Gerais']['Sintoma_SINAN'].unique())
        opts_alarme = sorted(df_sint_filtrado[df_sint_filtrado['Categoria_SINAN'] == 'Alarme']['Sintoma_SINAN'].unique())
        opts_choque = sorted(df_sint_filtrado[df_sint_filtrado['Categoria_SINAN'] == 'Choque']['Sintoma_SINAN'].unique())
        
        with f_col1:
            sel_gerais = st.multiselect("Sintomas Gerais", options=opts_gerais, placeholder="Exibir todos...")
        with f_col2:
            sel_alarme = st.multiselect("Sinais de Alarme", options=opts_alarme, placeholder="Exibir todos...")
        with f_col3:
            sel_choque = st.multiselect("Sinais de Choque", options=opts_choque, placeholder="Exibir todos...")
            
        st.divider()

        # =========================================================
        # 3. PLOTAGEM DOS GRÁFICOS
        # =========================================================
        c_left, c_right = st.columns([2.5, 1.5])
        
        def plotar_bloco_sintomas(df_cat, cor_barra, selecao_filtro):
            # Se o usuário escolheu algo no filtro, mantemos apenas a seleção no gráfico
            if selecao_filtro:
                df_cat = df_cat[df_cat['Sintoma_SINAN'].isin(selecao_filtro)]
                
            if df_cat.empty:
                return st.markdown("<p style='color:#7f8c8d; font-size:13px; font-style:italic;'>Nenhum registro para esta seleção.</p>", unsafe_allow_html=True)
                
            contagem = df_cat['Sintoma_SINAN'].value_counts().reset_index()
            contagem.columns = ['Sintoma', 'Total']
            contagem['Percentual'] = (contagem['Total'] / total_pacientes) * 100
            
            contagem = contagem.sort_values(by='Total', ascending=True)
            
            fig = px.bar(
                contagem, x='Percentual', y='Sintoma', orientation='h',
                text=contagem.apply(lambda r: f" {r['Total']:,} ({r['Percentual']:.1f}%)".replace(",", "."), axis=1),
                color_discrete_sequence=[cor_barra]
            )
            fig.update_layout(
                showlegend=False, xaxis_visible=False, yaxis_title="",
                margin=dict(l=10, r=10, t=5, b=5), height=max(130, len(contagem) * 35)
            )
            fig.update_traces(textposition='outside', textfont=dict(size=12, color='white' if cor_barra != '#2c5b6b' else None))
            st.plotly_chart(fig, use_container_width=True, config={'displayModeBar': False})

        with c_left:
            st.markdown("""
                <div style='background-color:#2c5b6b; color:white; padding:6px 15px; 
                font-weight:bold; text-transform:uppercase; font-size:13px; 
                margin-top:10px; margin-bottom:8px; border-radius:4px; letter-spacing: 0.5px;'>
                    Sintomas Apresentados (Gerais)
                </div>
            """, unsafe_allow_html=True)
            df_gerais = df_sint_filtrado[df_sint_filtrado['Categoria_SINAN'] == 'Gerais']
            plotar_bloco_sintomas(df_gerais, '#2c5b6b', sel_gerais) # Cor Azul

        with c_right:
            st.markdown("""
                <div style='background-color:#e67e22; color:white; padding:6px 15px; 
                font-weight:bold; text-transform:uppercase; font-size:13px; 
                margin-top:10px; margin-bottom:8px; border-radius:4px; letter-spacing: 0.5px;'>
                    Sinais de Alarme
                </div>
            """, unsafe_allow_html=True)
            df_alarme = df_sint_filtrado[df_sint_filtrado['Categoria_SINAN'] == 'Alarme']
            plotar_bloco_sintomas(df_alarme, '#e67e22', sel_alarme) # Cor Laranja
            
            st.markdown("""
                <div style='background-color:#c0392b; color:white; padding:6px 15px; 
                font-weight:bold; text-transform:uppercase; font-size:13px; 
                margin-top:18px; margin-bottom:8px; border-radius:4px; letter-spacing: 0.5px;'>
                    Sinais de Choque
                </div>
            """, unsafe_allow_html=True)
            df_choque = df_sint_filtrado[df_sint_filtrado['Categoria_SINAN'] == 'Choque']
            plotar_bloco_sintomas(df_choque, '#c0392b', sel_choque) # Cor Vermelha

    else:
        st.info("Aguardando sincronização de dados sintomatológicos (CIAP-2) ou não há casos para o filtro selecionado.")

with tabs[4]: # EXAMES - REFORMULAÇÃO COMPLETA PADRÃO SINAN
    st.subheader("🔬 Painel de Monitoramento de Exames Laboratoriais")
    
    # Carrega os dados transacionais do back-end
    df_ex_reais = db.get_exames_reais(engine, opcao, anos_sel)
    
    # Divisão do Layout: Gráficos expandidos à esquerda, Métricas Rápidas à direita
    c_left, c_right = st.columns([2.8, 1.2])
    
    with c_left:
        if not df_ex_reais.empty:
            # Normalização epidemiológica dos laudos textuais brutos
            def classificar_resultado(val):
                val_str = str(val).upper().strip()
                if any(x in val_str for x in ['POS', 'REA', 'ALT', 'CONF', 'DETEC', '+']):
                    return 'Positivo'
                elif any(x in val_str for x in ['NEG', 'NAO', 'NÃO', 'INDETEC', '-']):
                    return 'Negativo'
                else:
                    return 'Inconclusivo'
            
            df_ex_reais['Status'] = df_ex_reais['resultado_exame'].apply(classificar_resultado)
            
            # Heurística automatizada para separar os exames pelos procedimentos mais frequentes da base
            top_proceds = df_ex_reais['co_proced'].value_counts().index.tolist()
            
            # Estrutura nominal solicitada para o painel
            categorias_exames = [
                {"titulo": "Sorologia (IgM/IgG)", "id": top_proceds[0] if len(top_proceds) > 0 else None},
                {"titulo": "Pesquisa de Antígeno NS1", "id": top_proceds[1] if len(top_proceds) > 1 else None},
                {"titulo": "Pesquisa Genoma Vírus Dengue (RT-PCR)", "id": top_proceds[2] if len(top_proceds) > 2 else None}
            ]
            
            # Paleta de cores oficial de painéis de auditoria clínica
            cores_status = {'Positivo': '#4a6fa5', 'Negativo': '#2c3e50', 'Inconclusivo': '#95a5a6'}
            
            for cat in categorias_exames:
                # Faixa horizontal de cabeçalho estilo SINAN
                st.markdown(f"""
                    <div style='background-color:#8b0000; color:white; padding:6px 15px; 
                    font-weight:bold; text-transform:uppercase; font-size:13px; 
                    margin-top:18px; margin-bottom:8px; border-radius:4px; letter-spacing: 0.5px;'>
                        {cat['titulo']}
                    </div>
                """, unsafe_allow_html=True)
                
                if cat['id'] is not None:
                    df_cat = df_ex_reais[df_ex_reais['co_proced'] == cat['id']]
                else:
                    df_cat = pd.DataFrame(columns=['Status'])
                    
                # Agrupa garantindo a presença estrita das três barras de status
                contagem = df_cat['Status'].value_counts().reindex(['Positivo', 'Negativo', 'Inconclusivo'], fill_value=0).reset_index()
                contagem.columns = ['Resultado', 'Total']
                
                total_cat = contagem['Total'].sum()
                contagem['Percentual'] = (contagem['Total'] / total_cat * 100) if total_cat > 0 else 0
                
                if total_cat > 0:
                    # Renders gráficos horizontais sem legendas ou eixos poluidores
                    fig_cat = px.bar(
                        contagem,
                        x='Percentual',
                        y='Resultado',
                        orientation='h',
                        text=contagem.apply(lambda r: f" {r['Total']:,} ({r['Percentual']:.1f}%)".replace(",", ".") if r['Total'] > 0 else "0", axis=1),
                        color='Resultado',
                        color_discrete_map=cores_status,
                        category_orders={"Resultado": ["Inconclusivo", "Negativo", "Positivo"]}
                    )
                    fig_cat.update_layout(
                        showlegend=False,
                        xaxis_visible=False,
                        yaxis_title="",
                        margin=dict(l=10, r=10, t=5, b=5),
                        height=130
                    )
                    fig_cat.update_traces(textposition='inside', textfont=dict(color='white', weight='bold', size=12))
                    st.plotly_chart(fig_cat, use_container_width=True, config={'displayModeBar': False})
                else:
                    st.markdown("<p style='color:#7f8c8d; font-style:italic; font-size:13px; padding-left:10px;'>Nenhum registro de laudo localizado para este procedimento técnico.</p>", unsafe_allow_html=True)
        else:
            st.info("Aguardando sincronização de dados laboratoriais transacionais.")
            
    with c_right:
        st.markdown("""
            <div style='background-color:#333333; color:white; padding:6px 15px; 
            font-weight:bold; text-transform:uppercase; font-size:13px; 
            margin-bottom:20px; border-radius:4px; text-align:center; letter-spacing: 0.5px;'>
                Métricas Globais do Agravo
            </div>
        """, unsafe_allow_html=True)
        
        if not df.empty:
            total_notificados = len(df)
            total_confirmados = len(df[df['classificacao'].isin(['Dengue Clássica', 'Dengue Grave'])])
            total_grave = len(df[df['classificacao'] == 'Dengue Grave'])
            
            # Sinais de alarme inferidos clinicamente por registros febris agudos (>38.3°C) dentro dos confirmados
            total_alarme = len(df[(df['classificacao'] == 'Dengue Clássica') & (pd.to_numeric(df['temperatura'], errors='coerce') > 38.3)])
            
            # Container vertical de KPIs
            st.metric("Casos Notificados", f"{total_notificados:,}".replace(",", "."))
            st.metric("Casos Confirmados", f"{total_confirmados:,}".replace(",", "."), delta=f"{(total_confirmados/total_notificados*100):.1f}% de conversão", delta_color="inverse")
            st.metric("Dengue com Sinais de Alarme", f"{total_alarme:,}".replace(",", "."))
            st.metric("Dengue Grave", f"{total_grave:,}".replace(",", "."), delta="Atenção Crítica" if total_grave > 0 else None)
        else:
            st.metric("Casos Notificados", "0")
            st.metric("Casos Confirmados", "0")
            st.metric("Dengue com Sinais de Alarme", "0")
            st.metric("Dengue Grave", "0")

with tabs[5]: # UNIDADES
    st.subheader("📍 Monitoramento por Bairros (Localização da Unidade)")
    df_bairros, t_bairros = db.get_resumo_bairros(engine, tabela_atual, anos_sel) # <-- MUDOU AQUI
    #df_bairros, t_bairros = db.get_resumo_bairros(engine, anos_sel)
    
    c1, c2 = st.columns([1, 2])
    
    with c1:
        st.markdown("### Ranking de Bairros")
        # Tabela idêntica à que você mandou na imagem
        st.table(df_bairros) 
        
    with c2:
        fig_bairros = px.bar(
            df_bairros, 
            x='Confirmados', y='Bairro', 
            orientation='h',
            color_discrete_sequence=['#800000'],
            title="Distribuição de Casos por Bairro"
        )
        fig_bairros.update_layout(yaxis={'categoryorder':'total ascending'})
        st.plotly_chart(fig_bairros, use_container_width=True)

with tabs[6]:
    st.subheader("🏥 Resumo de Notificações por Unidade de Saúde")
    
    # Chamada da nova função que traz as unidades com 0 casos
    #df_unidades_comp, t_unid = db.get_resumo_unidades_completo(engine, anos_sel)
    df_unidades_comp, t_unid = db.get_resumo_unidades_completo(engine, tabela_atual, anos_sel) # <-- MUDOU AQUI
    
    col_t1, col_t2 = st.columns([2, 1])
    
    with col_t1:
        # Gráfico apenas das que possuem casos para não poluir
        fig_unid = px.bar(
            df_unidades_comp[df_unidades_comp['Casos'] > 0], 
            x='Casos', y='Unidade', orientation='h', 
            color_discrete_sequence=['#ff4b11'],
            title="Ranking de Unidades com Maior Incidência"
        )
        fig_unid.update_layout(yaxis={'categoryorder':'total ascending'})
        st.plotly_chart(fig_unid, use_container_width=True)
        
    with col_t2:
        st.markdown("**Lista Completa (Auditada)**")
        st.dataframe(df_unidades_comp, use_container_width=True, height=500)
    