#!/usr/bin/env python3
"""
LLM-Powered News Generator
===========================

This script generates synthetic news articles about specified entities using an LLM.
Perfect for testing the trending entity detection system.

Usage:
    # Generate news about entities
    python generate_news.py --entities "Tesla,Elon Musk,SpaceX" --count 6
    
    # Generate and inject directly into Neo4j
    python generate_news.py --entities "Tesla,Elon Musk" --count 8 --inject --analyze
    
    # Save to custom file
    python generate_news.py --entities "Biden,Trump,Ukraine" --count 10 --output political_news.json
"""

import sys
import os
import argparse
import json
from typing import Dict, Optional
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ner.entity_extractor import EntityExtractor
from src.db.neo4j_client import KnowledgeGraphDB
from src.analysis.entity_momentum import EntityMomentumAnalyzer
from src.visualization.pulse_graph import PulseGraphVisualizer

load_dotenv()

try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError:
    OLLAMA_AVAILABLE = False
    print("❌ Error: ollama not installed. Install with: pip install ollama")
    sys.exit(1)


def generate_news_articles(entities: list, count: int = 6) -> list:
    """
    Generate synthetic news articles using LLM.
    
    Args:
        entities: List of entity names to generate news about
        count: Number of articles to generate
    
    Returns:
        List of article dicts with title and content
    """
    entities_str = ", ".join(entities)
    
    prompt = f"""Generate EXACTLY {count} news articles about: {entities_str}

CRITICAL: Return ONLY valid JSON array. No explanations, no markdown.

Format (copy exactly):
[{{"title":"Headline here","content":"Content here mentioning {entities_str}. Second sentence."}},{{"title":"Another headline","content":"More content about {entities_str}."}}]

Requirements:
- Mention entities {count*2} times total across all articles
- Keep each article content SHORT (2 sentences max)
- Make it realistic breaking news style
- Return ONLY the JSON array, nothing else

Generate now:"""

    print(f"🤖 Generating {count} articles about: {entities_str}")
    print(f"   Using Ollama (llama3.2)...")
    
    response_text = ""
    max_retries = 3
    
    for attempt in range(max_retries):
        try:
            response = ollama.chat(
                model='llama3.2',
                messages=[
                    {
                        'role': 'system',
                        'content': 'You generate JSON only. No markdown, no explanations. Pure JSON array of objects with title and content fields.'
                    },
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ],
                options={
                    'temperature': 0.7,
                    'num_predict': 2000
                }
            )
            
            response_text = response['message']['content'].strip()
            
            # Extract JSON from response (handle cases where LLM adds markdown or extra text)
            if '```json' in response_text:
                response_text = response_text.split('```json')[1].split('```')[0].strip()
            elif '```' in response_text:
                response_text = response_text.split('```')[1].split('```')[0].strip()
            
            # Find the JSON array boundaries
            start_idx = response_text.find('[')
            end_idx = response_text.rfind(']')
            
            if start_idx != -1 and end_idx != -1:
                response_text = response_text[start_idx:end_idx+1]
            
            # Try to parse
            articles = json.loads(response_text)
            
            # Validate structure
            if isinstance(articles, list) and len(articles) > 0:
                for article in articles:
                    if 'title' not in article or 'content' not in article:
                        raise ValueError("Missing title or content field")
                
                print(f"   ✓ Generated {len(articles)} articles")
                return articles
            else:
                raise ValueError("Invalid article structure")
            
        except (json.JSONDecodeError, ValueError) as e:
            if attempt < max_retries - 1:
                print(f"   ⚠️  Attempt {attempt+1} failed, retrying...")
                continue
            else:
                print(f"   ❌ Error: Failed to generate valid JSON after {max_retries} attempts")
                print(f"   Last response: {response_text[:300]}...")
                print(f"   Error: {str(e)}")
                raise
        except Exception as e:
            print(f"   ❌ Error generating articles: {str(e)}")
            raise
    
    raise Exception("Failed to generate articles")


def inject_articles(db: KnowledgeGraphDB, extractor: EntityExtractor, articles: list):
    """
    Inject generated articles into Neo4j.
    
    Args:
        db: Neo4j database client
        extractor: Entity extractor
        articles: List of article dicts
    """
    print(f"\n📥 Injecting {len(articles)} articles into Neo4j...")
    
    for i, article in enumerate(articles, 1):
        # Generate timestamp (spread over last 24 hours)
        hours_ago = (len(articles) - i) * (24.0 / len(articles))
        published_date = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
        
        article_data = {
            'title': article['title'],
            'content': article['content'],
            'url': f"generated://{datetime.now().timestamp()}_{i}",
            'source': 'LLM Generated',
            'published_date': published_date.isoformat()
        }
        
        # Extract entities
        doc = extractor.nlp(article['content'])
        entities = []
        
        for ent in doc.ents:
            if ent.label_ in extractor.entity_types:
                entities.append({
                    "text": ent.text,
                    "label": ent.label_,
                    "start": ent.start_char,
                    "end": ent.end_char
                })
        
        # Store in Neo4j
        article_data['entities'] = entities
        db.insert_article(article_data)
        
        for entity in entities:
            db.insert_entity_mention(entity, article_data['url'], article_data['published_date'])
        
        print(f"   {i}/{len(articles)} - {article['title'][:60]}... ({len(entities)} entities)")
    
    print(f"   ✓ Injection complete")


def capture_snapshot(db: KnowledgeGraphDB) -> Dict:
    """Capture current trending state before generating news"""
    print(f"\n📸 Capturing BEFORE snapshot...")
    
    latest_timestamp = db.get_latest_article_timestamp()
    if latest_timestamp is None:
        print("   ⚠️  No articles found in database")
        return {"timestamp": None, "entities": {}}
    
    top_entities = db.get_top_entities(limit=100)
    
    entity_mentions = {}
    for entity in top_entities:
        mentions = db.get_entity_mentions_timeseries(entity["entity"])
        entity_mentions[entity["entity"]] = mentions
    
    min_mentions = int(os.getenv("MIN_MENTIONS", "3"))
    acceleration_threshold = float(os.getenv("ACCELERATION_THRESHOLD", "0.05"))
    
    analyzer = EntityMomentumAnalyzer(
        min_mentions=min_mentions,
        acceleration_threshold=acceleration_threshold,
        current_time=latest_timestamp
    )
    
    momentum_data = analyzer.analyze_all_entities(entity_mentions)
    
    snapshot = {
        "timestamp": latest_timestamp.isoformat() if latest_timestamp else None,
        "entities": {e["entity"]: e["trend"] for e in momentum_data}
    }
    
    trending = analyzer.get_trending_entities(momentum_data, top_n=50)
    print(f"   🔥 HOT: {len(trending['hot'])} entities")
    print(f"   ❄️  COOLING: {len(trending['cooling'])} entities")
    print(f"   ⚪ STABLE: {len(trending['stable'])} entities")
    
    return snapshot


def reanalyze_momentum(db: KnowledgeGraphDB, before_snapshot: Optional[Dict] = None):
    """Re-analyze entity momentum with updated data and show comparison"""
    print(f"\n🔄 Re-analyzing entity momentum...")
    
    latest_timestamp = db.get_latest_article_timestamp()
    print(f"   Reference time: {latest_timestamp}")
    
    top_entities = db.get_top_entities(limit=100)
    
    entity_mentions = {}
    for entity in top_entities:
        mentions = db.get_entity_mentions_timeseries(entity["entity"])
        entity_mentions[entity["entity"]] = mentions
    
    min_mentions = int(os.getenv("MIN_MENTIONS", "3"))
    acceleration_threshold = float(os.getenv("ACCELERATION_THRESHOLD", "0.05"))
    
    analyzer = EntityMomentumAnalyzer(
        min_mentions=min_mentions,
        acceleration_threshold=acceleration_threshold,
        current_time=latest_timestamp
    )
    
    momentum_data = analyzer.analyze_all_entities(entity_mentions)
    trending = analyzer.get_trending_entities(momentum_data, top_n=50)
    
    print(f"\n" + "=" * 80)
    print(f"UPDATED TRENDING ENTITIES")
    print(f"=" * 80)
    
    if before_snapshot:
        newly_hot = []
        for e in trending['hot']:
            old_trend = before_snapshot["entities"].get(e["entity"])
            if old_trend and old_trend != "hot":
                newly_hot.append((e, old_trend))
        
        if newly_hot:
            print(f"\n🆕 NEWLY TRENDING ({len(newly_hot)} entities changed to HOT):")
            for e, old_trend in newly_hot[:10]:
                print(f"  ⬆️  {e['entity']:30s} {old_trend:8s} → 🔥 HOT | λ={e['lambda_today']:.4f}/h  v={e['velocity']:+.4f}  a={e['acceleration']:+.4f}")
    
    print(f"\n🔥 HOT ({len(trending['hot'])} entities):")
    for i, e in enumerate(trending['hot'][:10], 1):
        print(f"  {i:2}. {e['entity']:30s} λ={e['lambda_today']:.4f}/h  v={e['velocity']:+.4f}  a={e['acceleration']:+.4f}")
    
    print(f"\n❄️  COOLING ({len(trending['cooling'])} entities):")
    for i, e in enumerate(trending['cooling'][:5], 1):
        print(f"  {i}. {e['entity']:30s} λ={e['lambda_today']:.4f}/h  v={e['velocity']:+.4f}  a={e['acceleration']:+.4f}")
    
    print(f"\n⚪ STABLE ({len(trending['stable'])} entities):")
    for i, e in enumerate(trending['stable'][:5], 1):
        print(f"  {i}. {e['entity']:30s} λ={e['lambda_today']:.4f}/h  v={e['velocity']:+.4f}  a={e['acceleration']:+.4f}")
    
    print(f"\n" + "=" * 80)
    
    print(f"\n📊 Creating complete dashboard with all visualizations...")
    visualizer = PulseGraphVisualizer()
    complete_fig = visualizer.create_complete_dashboard(momentum_data, before_snapshot=before_snapshot, top_n=50)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    viz_filename = f"data/visualizations/complete_dashboard_{timestamp}.html"
    visualizer.save_html(complete_fig, viz_filename)
    print(f"   ✓ Saved complete dashboard to: {viz_filename}")
    print(f"   📈 Includes: Pulse Graph + Bar Chart + Pie Chart + Phase Space Plot")
    
    return momentum_data, trending


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic news using LLM")
    parser.add_argument('--entities', type=str, required=True, 
                       help='Comma-separated list of entities (e.g., "Tesla,Elon Musk,SpaceX")')
    parser.add_argument('--count', type=int, default=6, 
                       help='Number of articles to generate (default: 6)')
    parser.add_argument('--output', type=str, default=None,
                       help='Output JSON file (default: auto-generated name)')
    parser.add_argument('--inject', action='store_true',
                       help='Inject generated articles into Neo4j')
    parser.add_argument('--analyze', action='store_true',
                       help='Re-analyze momentum after injection (requires --inject)')
    
    args = parser.parse_args()
    
    if not OLLAMA_AVAILABLE:
        print("❌ Ollama is required. Install with: pip install ollama")
        return
    
    print("=" * 80)
    print("LLM-POWERED NEWS GENERATOR")
    print("=" * 80)
    
    # Parse entities
    entities = [e.strip() for e in args.entities.split(',')]
    print(f"\n📋 Target entities: {', '.join(entities)}")
    print(f"📊 Articles to generate: {args.count}")
    
    # Generate articles
    articles = generate_news_articles(entities, args.count)
    
    # Save to file
    if args.output:
        output_file = args.output
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        entity_slug = "_".join(entities[0].split()[:2]).lower()
        output_file = f"data/raw/{entity_slug}_news_{timestamp}.json"
    
    with open(output_file, 'w') as f:
        json.dump(articles, f, indent=2)
    print(f"\n💾 Saved to: {output_file}")
    
    # Inject if requested
    if args.inject:
        extractor = EntityExtractor()
        db = KnowledgeGraphDB(
            uri=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            user=os.getenv("NEO4J_USER", "neo4j"),
            password=os.getenv("NEO4J_PASSWORD", "password"),
        )
        
        before_snapshot = None
        if args.analyze:
            before_snapshot = capture_snapshot(db)
        
        inject_articles(db, extractor, articles)
        
        if args.analyze:
            momentum_data, trending = reanalyze_momentum(db, before_snapshot)
            
            momentum_filename = os.path.basename(output_file).replace('.json', '_momentum.json')
            momentum_file = f"data/processed/{momentum_filename}"
            with open(momentum_file, 'w') as f:
                json.dump({"momentum": momentum_data, "trending": trending}, f, indent=2)
            print(f"\n💾 Saved momentum data to: {momentum_file}")
        
        db.close()
    
    print(f"\n✅ Done!")


if __name__ == "__main__":
    main()
