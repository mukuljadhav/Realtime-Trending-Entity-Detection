import sys
import os
import glob
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.scraper.bloomberg_scraper import BloombergScraper
from src.ner.entity_extractor import EntityExtractor
from src.db.neo4j_client import KnowledgeGraphDB
from src.analysis.entity_momentum import EntityMomentumAnalyzer
from src.visualization.pulse_graph import PulseGraphVisualizer


def find_recent_data(data_dir: str, pattern: str, max_age_hours: int = 6):
    files = glob.glob(os.path.join(data_dir, pattern))
    if not files:
        return None
    
    files.sort(key=os.path.getmtime, reverse=True)
    latest_file = files[0]
    
    file_age = datetime.now() - datetime.fromtimestamp(os.path.getmtime(latest_file))
    if file_age < timedelta(hours=max_age_hours):
        return latest_file
    return None


def main():
    load_dotenv()
    
    lookback_days = int(os.getenv("LOOKBACK_DAYS", "10"))

    print("=" * 80)
    print("Dynamic Knowledge Graph - Entity Momentum Tracker")
    print(f"Lookback Period: {lookback_days} days")
    print("=" * 80)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    print("\n[1/6] Checking for recent data...")
    cached_articles_file = find_recent_data("data/raw", "bloomberg_articles_*.json")
    
    if cached_articles_file:
        print(f"✓ Found recent data: {os.path.basename(cached_articles_file)}")
        print(f"  Age: {(datetime.now() - datetime.fromtimestamp(os.path.getmtime(cached_articles_file))).seconds // 60} minutes old")
        print("  Skipping scraping (use data < 6 hours old)")
        articles_file = cached_articles_file
        with open(articles_file, 'r') as f:
            articles = json.load(f)
    else:
        print(f"No recent data found. Scraping Bloomberg articles (last {lookback_days} days)...")
        scraper = BloombergScraper()
        articles_file = f"data/raw/bloomberg_articles_{timestamp}.json"
        articles = scraper.run(days_back=lookback_days, output_file=articles_file)
    
    if len(articles) == 0:
        print("\n⚠️  WARNING: No articles were scraped. This could be due to:")
        print("   - RSS feed format changes")
        print("   - Network connectivity issues")
        print("   - Articles older than cutoff date")
        print("\n❌ Cannot continue pipeline without articles. Exiting...")
        return

    print(f"\n[2/6] Extracting entities from {len(articles)} articles...")
    extractor = EntityExtractor()
    entity_data = extractor.run(
        articles_file, f"data/processed/entities_{timestamp}.json"
    )

    print("\n[3/6] Connecting to Neo4j and storing data...")
    db = KnowledgeGraphDB(
        uri=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        user=os.getenv("NEO4J_USER", "neo4j"),
        password=os.getenv("NEO4J_PASSWORD", "password"),
    )

    db.create_schema()
    db.insert_articles_with_entities(entity_data["articles"])

    print("\n[4/6] Calculating entity momentum...")
    top_entities = db.get_top_entities(limit=100)

    entity_mentions = {}
    for entity in top_entities:
        mentions = db.get_entity_mentions_timeseries(entity["entity"])
        entity_mentions[entity["entity"]] = mentions

    # Get latest article timestamp for relative time calculations
    latest_timestamp = db.get_latest_article_timestamp()
    if latest_timestamp:
        print(f"  Latest article timestamp: {latest_timestamp}")
        print(f"  Using relative time calculations (simulates real-time)")
    else:
        print("  Warning: No articles found, using current time")
        latest_timestamp = None
    
    # Load config from environment
    min_mentions = int(os.getenv("MIN_MENTIONS", "3"))
    acceleration_threshold = float(os.getenv("ACCELERATION_THRESHOLD", "0.05"))
    
    # Initialize momentum analyzer with relative timestamp
    analyzer = EntityMomentumAnalyzer(
        min_mentions=min_mentions,
        acceleration_threshold=acceleration_threshold,
        current_time=latest_timestamp
    )
    
    momentum_data = analyzer.analyze_all_entities(entity_mentions)
    trending = analyzer.get_trending_entities(momentum_data, top_n=50)

    momentum_file = f"data/processed/momentum_{timestamp}.json"
    analyzer.save_momentum_data(
        {"momentum": momentum_data, "trending": trending}, momentum_file
    )

    print(f"\n[5/6] Creating visualizations...")
    visualizer = PulseGraphVisualizer()

    complete_dashboard = visualizer.create_complete_dashboard(momentum_data, top_n=50)
    visualizer.save_html(complete_dashboard, f"data/visualizations/complete_dashboard_{timestamp}.html")

    print("\n[6/6] Generating summary report...")
    print("\n" + "=" * 80)
    print("TRENDING ENTITIES SUMMARY (Arrival Rate Methodology)")
    print("=" * 80)
    
    if latest_timestamp:
        print(f"\n📅 Reference Time: {latest_timestamp.strftime('%Y-%m-%d %H:%M:%S')} (latest article)")
        print(f"   All calculations relative to this timestamp")

    print(f"\n🔥 HOT Entities (Accelerating - {len(trending['hot'])} total):")
    for i, entity in enumerate(trending["hot"][:10], 1):
        print(
            f"  {i:2d}. {entity['entity']:30s} | "
            f"λ={entity.get('lambda_today', 0):6.4f}/h | v={entity.get('velocity', 0):+7.4f} | "
            f"a={entity.get('acceleration', 0):+7.4f} | μ={entity.get('momentum_score', 0):7.4f}"
        )

    print(f"\n❄️  COOLING Entities (Decelerating - {len(trending['cooling'])} total):")
    for i, entity in enumerate(trending["cooling"][:10], 1):
        print(
            f"  {i:2d}. {entity['entity']:30s} | "
            f"λ={entity.get('lambda_today', 0):6.4f}/h | v={entity.get('velocity', 0):+7.4f} | "
            f"a={entity.get('acceleration', 0):+7.4f} | μ={entity.get('momentum_score', 0):7.4f}"
        )

    print(f"\n⚪ STABLE Entities (Steady - {len(trending['stable'])} total):")
    for i, entity in enumerate(trending["stable"][:5], 1):
        print(
            f"  {i:2d}. {entity['entity']:30s} | "
            f"λ={entity.get('lambda_today', 0):6.4f}/h | v={entity.get('velocity', 0):+7.4f} | "
            f"a={entity.get('acceleration', 0):+7.4f} | μ={entity.get('momentum_score', 0):7.4f}"
        )
    
    print("\n" + "=" * 80)
    print("Legend:")
    print("  λ (lambda) = Arrival rate (mentions per hour)")
    print("  v = Velocity (change in λ)")
    print("  a = Acceleration (change in velocity)")
    print("  μ (mu) = Momentum score (composite metric)")
    print("=" * 80)

    print("\n" + "=" * 80)
    print("✓ Pipeline completed successfully!")
    print(f"  - Articles scraped: {len(articles)}")
    print(f"  - Unique entities: {entity_data['statistics']['total_unique_entities']}")
    print(f"  - Entities analyzed: {len(momentum_data)}")
    print(
        f"  - Complete dashboard: data/visualizations/complete_dashboard_{timestamp}.html"
    )
    print("=" * 80)

    db.close()


if __name__ == "__main__":
    main()
