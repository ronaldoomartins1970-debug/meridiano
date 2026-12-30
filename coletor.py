import json
import re
import time
import hashlib
from datetime import datetime, timezone
import feedparser
from deep_translator import GoogleTranslator

FEEDS = [
    {"fonte": "BBC World", "categoria": "Geopolítica", "url": "http://feeds.bbci.co.uk/news/world/rss.xml"},
    {"fonte": "BBC Business", "categoria": "Economia", "url": "http://feeds.bbci.co.uk/news/business/rss.xml"},
    {"fonte": "Al Jazeera", "categoria": "Geopolítica", "url": "https://www.aljazeera.com/xml/rss/all.xml"},
    {"fonte": "CNBC World", "categoria": "Geopolítica", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362"},
    {"fonte": "CNBC Economy", "categoria": "Economia", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258"},
    {"fonte": "The Guardian World", "categoria": "Geopolítica", "url": "https://www.theguardian.com/world/rss"},
    {"fonte": "The Guardian Economics", "categoria": "Economia", "url": "https://www.theguardian.com/business/economics/rss"},
    {"fonte": "NPR World", "categoria": "Geopolítica", "url": "https://feeds.npr.org/1004/rss.xml"},
    {"fonte": "NPR Economy", "categoria": "Economia", "url": "https://feeds.npr.org/1017/rss.xml"},
]

PALAVRAS_MACRO = [
    "petróleo", "oil", "brent", "opep", "opec", "juros", "fed", "bce", "ecb",
    "inflação", "inflation", "dólar", "dollar", "china", "eua", "tarifa", "tariff",
    "sanções", "sanctions", "pib", "gdp", "energia", "gás", "trigo", "soja",
    "milho", "commodities", "banco central", "recessão", "comércio", "guerra", "otan", "nato"
]

def limpar_html(texto):
    if not texto:
        return ""
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto

def traduzir_texto(tradutor, texto):
    if not texto:
        return ""
    try:
        return tradutor.translate(texto[:1500])
    except Exception:
        return texto

def detectar_radar_macro(texto_completo):
    texto_lower = texto_completo.lower()
    encontrados = []
    mapa_tags = {
        "Energia & Petróleo": ["petróleo", "oil", "brent", "opep", "opec", "gás", "energia"],
        "Juros & Câmbio": ["juros", "fed", "bce", "ecb", "dólar", "dollar", "banco central", "inflação", "inflation"],
        "Comércio & Tarifas": ["tarifa", "tariff", "sanções", "sanctions", "comércio", "exportação", "importação"],
        "Commodities & Agro": ["trigo", "soja", "milho", "commodities", "alimentos", "grãos"],
        "Risco Geopolítico": ["guerra", "conflito", "otan", "nato", "míssil", "fronteira", "segurança"]
    }
    for tag, termos in mapa_tags.items():
        if any(t in texto_lower for t in termos):
            encontrados.append(tag)
    return encontrados[:2]

def gerar_id(link, titulo):
    base = (link or titulo).encode("utf-8")
    return hashlib.md5(base).hexdigest()[:12]

def carregar_existentes(caminho="dados.json"):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            dados = json.load(f)
            return {item["id"]: item for item in dados.get("noticias", [])}
    except Exception:
        return {}

def main():
    tradutor = GoogleTranslator(source="auto", target="pt")
    cache_anterior = carregar_existentes()
    noticias_coletadas = []
    ids_vistos = set()

    for feed_info in FEEDS:
        try:
            parsed = feedparser.parse(feed_info["url"])
            for entry in parsed.entries[:6]:
                link = entry.get("link", "").strip()
                titulo_orig = limpar_html(entry.get("title", ""))
                resumo_orig = limpar_html(entry.get("summary", "") or entry.get("description", ""))

                if not titulo_orig or not link:
                    continue

                item_id = gerar_id(link, titulo_orig)
                if item_id in ids_vistos:
                    continue
                ids_vistos.add(item_id)

                if item_id in cache_anterior:
                    noticias_coletadas.append(cache_anterior[item_id])
                    continue

                titulo_pt = traduzir_texto(tradutor, titulo_orig)
                resumo_pt = traduzir_texto(tradutor, resumo_orig[:420])
                if len(resumo_orig) > 420 and not resumo_pt.endswith("..."):
                    resumo_pt += "..."

                data_pub = entry.get("published", "") or entry.get("updated", "")
                timestamp_coleta = datetime.now(timezone.utc).isoformat()
                tags_macro = detectar_radar_macro(f"{titulo_pt} {resumo_pt}")

                noticias_coletadas.append({
                    "id": item_id,
                    "categoria": feed_info["categoria"],
                    "fonte": feed_info["fonte"],
                    "titulo": titulo_pt,
                    "resumo": resumo_pt or "Acesse a matéria original para leitura completa.",
                    "link": link,
                    "data_publicacao": data_pub,
                    "coletado_em": timestamp_coleta,
                    "tags_macro": tags_macro
                })
                time.sleep(0.35)
        except Exception as e:
            print(f"Erro ao processar {feed_info['fonte']}: {e}")

    noticias_coletadas.sort(key=lambda x: x.get("coletado_em", ""), reverse=True)
    noticias_finais = noticias_coletadas[:60]

    saida = {
        "atualizado_em": datetime.now(timezone.utc).isoformat(),
        "total": len(noticias_finais),
        "fontes_ativas": len(FEEDS),
        "noticias": noticias_finais
    }

    with open("dados.json", "w", encoding="utf-8") as f:
        json.dump(saida, f, ensure_ascii=False, indent=2)

    print(f"Sucesso: {len(noticias_finais)} notícias salvas em dados.json")

if __name__ == "__main__":
    main()
