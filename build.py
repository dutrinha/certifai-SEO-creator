import json
import os
import time
import shutil
import datetime
from typing import List, Dict, Optional

# Tenta importar dotenv/google-generativeai
try:
    from dotenv import load_dotenv
    import google.generativeai as genai
except ImportError:
    print("ERRO: Bibliotecas necessárias não encontradas.")
    print("Execute: pip install google-generativeai python-dotenv")
    exit(1)

# Configurações do Projeto
OUTPUT_DIR = "site_pronto"
TEMPLATE_FILE = "template.html"
ENV_FILE = ".env"
TEMAS_FILE = "temas.json"
MODEL_NAME = "gemini-2.5-flash-lite"
DOMAIN = "https://certifai.com.br"

# Configuração de Contexto (SEO e Provas)
CONTEXTO_PROVAS = """
Atenção para as atualizações das Certificações Anbima em 2026:
1. A estrutura de certificações está mudando. O mercado está migrando para:
   - CPA (Certificação Profissional Anbima - Varejo/Obrigatório para fazer as outras certificações)
   - C-Pro R (Certificação Profissional Anbima de Relacionamento - Varejo/Alta Renda)
   - C-Pro I (Certificação Profissional Anbima de Investimento - Especialista em Investimentos)
2. Termos antigos (CPA-10, CPA-20, CEA) DEVEM ser trocados pelas novas certificações (CPA-10=CPA, CPA-20=C-Pro R, CEA=C-Pro I)
3. Mantenha o foco em educar sobre o conceito financeiro (ex: o que é swap), usando os exames apenas como contexto de carreira ou para dar dicas da prova.
"""

class ContentGenerator:
    def __init__(self):
        load_dotenv(ENV_FILE)
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            print("❌ ERRO: GEMINI_API_KEY não encontrada no arquivo .env")
            exit(1)
        
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            generation_config={"response_mime_type": "application/json"}
        )
        print(f"✅ Cliente Gemini inicializado ({MODEL_NAME}).")

    def generate_article(self, topic: str) -> Optional[Dict]:
        """Solicita ao Gemini o conteúdo estruturado em JSON."""
        print(f"🤖 Gerando conteúdo para: {topic}...")
        
        prompt = f"""
        Atue como um Engenheiro de SEO e GEO Especialista em Finanças para o CertifAI.
        Escreva um artigo técnico e educativo sobre: "{topic}".
        
        CONTEXTO:
        {CONTEXTO_PROVAS}
        
        REGRAS DE CONTEÚDO (YMYL):
        1. Preciso e técnico, sem alucinações.
        2. Tags HTML semânticas (<h2>, <p>, <ul>, <li>, <strong>). 
        3. NÃO use <h1> no corpo do texto e NÃO inclua <html>/<body>.
        4. Crie uma "Dica de Prova" especial: um parágrafo curto explicando como esse tema costuma cair na prova (pegadinhas, foco da questão).
        
        RETORNE JSON ESTRITO:
        {{
            "titulo": "Título SEO (H1)",
            "slug": "url-amigavel",
            "keyword": "Palavra-chave principal",
            "descricao_seo": "Meta description (140-160 chars)",
            "dica_prova": "Texto curto da dica de prova (sem html)",
            "conteudo_html": "<p>Conteúdo...</p>"
        }}
        """

        try:
            response = self.model.generate_content(prompt)
            data = json.loads(response.text)
            return data
        except Exception as e:
            print(f"❌ Erro ao gerar {topic}: {e}")
            return None

def generate_vercel_config():
    """Cria arquivo de configuração para deploy na Vercel."""
    config = {
        "version": 2,
        "cleanUrls": True,
        "trailingSlash": False,
        "headers": [
            {
                "source": "/(.*)",
                "headers": [
                    {"key": "X-Content-Type-Options", "value": "nosniff"},
                    {"key": "X-Frame-Options", "value": "DENY"},
                    {"key": "X-XSS-Protection", "value": "1; mode=block"}
                ]
            }
        ]
    }
    path = os.path.join(OUTPUT_DIR, "vercel.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    print("⚡ Arquivo vercel.json gerado.")

def copy_assets():
    """Gerencia cópia de arquivos estáticos como favicon."""
    favicon_source = "favicon.png"
    favicon_dest = os.path.join(OUTPUT_DIR, "favicon.png")
    
    if os.path.exists(favicon_source):
        shutil.copy(favicon_source, favicon_dest)
        print("📁 Asset copiado: favicon.png")
    else:
        print("⚠️ Aviso: favicon.png não encontrado na raiz.")

def build_schema_json(data: Dict, canonical_url: str) -> str:
    """Gera JSON-LD para Schema.org Article."""
    schema = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": data.get("titulo"),
        "description": data.get("descricao_seo"),
        "image": "https://certifai.com.br/share-image.jpg", # Placeholder
        "author": {
            "@type": "Organization",
            "name": "CertifAI"
        },
        "publisher": {
            "@type": "Organization",
            "name": "CertifAI",
            "logo": {
                "@type": "ImageObject",
                "url": "https://certifai.com.br/favicon.png"
            }
        },
        "datePublished": datetime.date.today().isoformat(),
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": canonical_url
        }
    }
    return json.dumps(schema, indent=2)

def save_page(data: Dict, template: str):
    """Compila o HTML final injetando dados e assets."""
    if not data:
        return

    # Lê o favicon e converte para base64 para hard-coding
    favicon_base64 = ""
    if os.path.exists("favicon.png"):
        import base64
        with open("favicon.png", "rb") as image_file:
            favicon_base64 = "data:image/png;base64," + base64.b64encode(image_file.read()).decode('utf-8')

    # Dados Básicos com .get() para segurança
    slug = data.get("slug", "erro-slug")
    titulo = data.get("titulo", "Sem Título")
    conteudo = data.get("conteudo_html", "")
    desc_seo = data.get("descricao_seo", "")
    keyword = data.get("keyword", "Finanças")
    dica_texto = data.get("dica_prova", "")

    # URLs
    filename = f"{slug}.html"
    filepath = os.path.join(OUTPUT_DIR, filename)
    canonical_url = f"{DOMAIN}/{slug}" # cleanUrl (sem .html) para SEO

    # Componente: Dica de Prova (Renderização Condicional Manual)
    html_dica = ""
    if dica_texto:
        html_dica = f"""
        <div class="exam-tip-box">
            <h3>
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
                Dica de Prova
            </h3>
            <p>{dica_texto}</p>
        </div>
        """

    # Schema JSON-LD
    schema_json = build_schema_json(data, canonical_url)

    # Injeção no Template
    html = template
    html = html.replace("{{titulo}}", titulo)
    html = html.replace("{{descricao_seo}}", desc_seo)
    html = html.replace("{{canonical_url}}", canonical_url)
    html = html.replace("{{conteudo_html}}", conteudo)
    html = html.replace("{{keyword}}", keyword)
    html = html.replace("{{dica_visual}}", html_dica)
    html = html.replace("{{schema_json}}", schema_json)
    html = html.replace("{{favicon_base64}}", favicon_base64)
    
    # Salvar Arquivo
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    
    print(f"✅ Página gerada: {filename}")

def load_topics():
    if os.path.exists(TEMAS_FILE):
        with open(TEMAS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return ["O que é Swap"] # Fallback

def create_index(processed_files: List[Dict], template: str):
    """Gera uma index bonita com os artigos."""
    if not processed_files:
        return
        
    index_content = "<div style='display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 2rem;'>"
    
    for page in processed_files:
        slug = page.get('slug')
        titulo = page.get('titulo')
        desc = page.get('descricao_seo', '')
        
        card = f"""
        <div style="background: white; border: 1px solid #e2e8f0; border-radius: 12px; padding: 1.5rem; transition: all 0.2s;" onmouseover="this.style.borderColor='#00C853'; this.style.transform='translateY(-2px)'" onmouseout="this.style.borderColor='#e2e8f0'; this.style.transform='translateY(0)'">
            <h3 style="margin-top:0; margin-bottom: 0.5rem; font-size: 1.2rem;"><a href="{slug}" style="color: #1a202c; text-decoration: none;">{titulo}</a></h3>
            <p style="font-size: 0.95rem; color: #64748b; line-height: 1.5; margin-bottom: 1rem;">{desc}</p>
            <a href="{slug}" style="font-weight: 600; font-size: 0.9rem;">Ler artigo &rarr;</a>
        </div>
        """
        index_content += card
        
    index_content += "</div>"
    
    index_data = {
        "titulo": "CertifAI - Biblioteca de Estudos",
        "slug": "index",
        "keyword": "Certificações Anbima",
        "descricao_seo": "Guia completo e gratuito para certificações financeiras (CPA, C-Pro).",
        "conteudo_html": f"<p style='font-size: 1.2rem; margin-bottom: 2rem;'>Explore nossa base de conhecimento gerada por inteligência artificial, revisada para garantir sua aprovação.</p>{index_content}",
        "dica_prova": "" # Sem dica na home
    }
    
    save_page(index_data, template)

def main():
    print("🚀 Iniciando Build do CertifAI SEO Engine...")
    
    # 1. Configurar Ambiente
    generator = ContentGenerator()
    
    # 2. Preparar Diretórios e Assets
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        
    copy_assets()
    generate_vercel_config()
    
    # 3. Carregar Template
    try:
        with open(TEMPLATE_FILE, "r", encoding="utf-8") as f:
            template = f.read()
    except FileNotFoundError:
        print(f"❌ Erro Crítico: {TEMPLATE_FILE} não encontrado.")
        return

    # 4. Pipeline de Geração
    topicos = load_topics()
    print(f"📋 Processando {len(topicos)} tópicos...")
    
    processed_files = []
    for topic in topicos:
        data = generator.generate_article(topic)
        if data:
            save_page(data, template)
            processed_files.append(data)
            time.sleep(1) # Rate limit friendly
            
    # 5. Gerar Index
    create_index(processed_files, template)
    
    # 6. Gerar Sitemap XML
    generate_sitemap()
    
    print("\n✅ Build finalizado com sucesso!")

def generate_sitemap():
    """Gera o sitemap.xml listando todas as páginas geradas."""
    print("🗺️ Gerando sitemap.xml...")
    
    files = [f for f in os.listdir(OUTPUT_DIR) if f.endswith(".html") and f != "index.html"]
    
    sitemap_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    sitemap_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    
    # Adiciona a Home
    sitemap_content += '   <url>\n'
    sitemap_content += f'      <loc>{DOMAIN}/</loc>\n'
    sitemap_content += f'      <lastmod>{datetime.date.today().isoformat()}</lastmod>\n'
    sitemap_content += '      <priority>1.0</priority>\n'
    sitemap_content += '   </url>\n'

    for filename in files:
        slug = filename.replace(".html", "")
        url = f"{DOMAIN}/{slug}"
        
        sitemap_content += '   <url>\n'
        sitemap_content += f'      <loc>{url}</loc>\n'
        sitemap_content += f'      <lastmod>{datetime.date.today().isoformat()}</lastmod>\n'
        sitemap_content += '      <priority>0.8</priority>\n'
        sitemap_content += '   </url>\n'
        
    sitemap_content += '</urlset>'
    
    with open(os.path.join(OUTPUT_DIR, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap_content)
        
    print(f"✅ Sitemap gerado com {len(files) + 1} URLs.")

if __name__ == "__main__":
    main()