import sys
import os
from dotenv import load_dotenv

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.db.neo4j_client import KnowledgeGraphDB
from src.analysis.entity_momentum import EntityMomentumAnalyzer


class TrendQuery:
    def __init__(self):
        load_dotenv()
        self.db = KnowledgeGraphDB(
            uri=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            user=os.getenv("NEO4J_USER", "neo4j"),
            password=os.getenv("NEO4J_PASSWORD", "password"),
        )
        self.analyzer = EntityMomentumAnalyzer()
        
    def get_all_momentum_data(self):
        top_entities = self.db.get_top_entities(limit=100)
        
        entity_mentions = {}
        for entity in top_entities:
            mentions = self.db.get_entity_mentions_timeseries(entity["entity"])
            entity_mentions[entity["entity"]] = mentions
        
        momentum_data = self.analyzer.analyze_all_entities(entity_mentions)
        return momentum_data
    
    def query_by_entity_type(self, entity_type: str = ""):
        print(f"\n{'='*80}")
        print(f"QUERY: Entities by Type - {entity_type if entity_type else 'ALL'}")
        print(f"{'='*80}\n")
        
        query = """
        MATCH (e:Entity)
        WHERE $entity_type = '' OR e.type = $entity_type
        WITH e, size((e)<-[:MENTIONS]-()) as mention_count
        ORDER BY mention_count DESC
        LIMIT 50
        RETURN e.name as entity, e.type as type, mention_count
        """
        
        results = self.db.execute_query(query, {"entity_type": entity_type or ""})
        
        if not results:
            print("No results found.")
            return []
        
        entity_names = [r["entity"] for r in results]
        
        entity_mentions = {}
        for entity_name in entity_names:
            mentions = self.db.get_entity_mentions_timeseries(entity_name)
            if mentions:
                entity_mentions[entity_name] = mentions
        
        momentum_data = self.analyzer.analyze_all_entities(entity_mentions)
        
        for data in momentum_data[:20]:
            entity_type_from_db = next((r["type"] for r in results if r["entity"] == data["entity"]), "UNKNOWN")
            print(f"📊 {data['entity']:30s} [{entity_type_from_db:6s}]")
            print(f"   Trend: {data['trend']:10s} | Velocity: {data['velocity']:+4d} | Momentum: {data['momentum_score']:+7.2f}")
            print(f"   Last 24h: {data['last_24hrs']:3d} | Previous: {data['previous_days']:3d} | Change: {data['change_percentage']:+6.2f}%")
            print()
        
        return momentum_data
    
    def query_hot_entities(self, limit: int = 20):
        print(f"\n{'='*80}")
        print(f"QUERY: 🔥 HOT Entities (Accelerating)")
        print(f"{'='*80}\n")
        
        momentum_data = self.get_all_momentum_data()
        hot = [e for e in momentum_data if e["trend"] == "hot"][:limit]
        
        for i, entity in enumerate(hot, 1):
            print(f"{i:2d}. {entity['entity']:30s} | "
                  f"Velocity: {entity['velocity']:+4d} | "
                  f"Accel: {entity['acceleration']:+4d} | "
                  f"Momentum: {entity['momentum_score']:+7.2f}")
        
        return hot
    
    def query_cooling_entities(self, limit: int = 20):
        print(f"\n{'='*80}")
        print(f"QUERY: ❄️  COOLING Entities (Decelerating)")
        print(f"{'='*80}\n")
        
        momentum_data = self.get_all_momentum_data()
        cooling = [e for e in momentum_data if e["trend"] == "cooling"][:limit]
        
        for i, entity in enumerate(cooling, 1):
            print(f"{i:2d}. {entity['entity']:30s} | "
                  f"Velocity: {entity['velocity']:+4d} | "
                  f"Accel: {entity['acceleration']:+4d} | "
                  f"Momentum: {entity['momentum_score']:+7.2f}")
        
        return cooling
    
    def query_entity_detail(self, entity_name: str):
        print(f"\n{'='*80}")
        print(f"QUERY: Entity Detail - {entity_name}")
        print(f"{'='*80}\n")
        
        mentions = self.db.get_entity_mentions_timeseries(entity_name)
        
        if not mentions:
            print(f"❌ No data found for entity: {entity_name}")
            return None
        
        momentum = self.analyzer.analyze_entity_momentum(entity_name, mentions)
        
        print(f"Entity: {momentum['entity']}")
        print(f"Total Mentions: {momentum['total_mentions']}")
        print(f"Trend: {momentum['trend']}")
        print(f"\nTime Windows:")
        for window, count in momentum['mentions'].items():
            print(f"  {window:15s}: {count:3d} mentions")
        
        print(f"\nDynamics:")
        print(f"  Velocity:     {momentum['velocity']:+6d} (daily change)")
        print(f"  Acceleration: {momentum['acceleration']:+6d} (trend change)")
        print(f"  Momentum:     {momentum['momentum_score']:+8.2f} (composite score)")
        print(f"  Change %:     {momentum['change_percentage']:+6.2f}%")
        
        print(f"\nRecent Articles ({len(mentions[:5])} most recent):")
        for i, mention in enumerate(sorted(mentions, key=lambda x: x['timestamp'], reverse=True)[:5], 1):
            print(f"  {i}. {mention['article_title'][:70]}")
            print(f"     {mention['timestamp'].strftime('%Y-%m-%d %H:%M')}")
        
        return momentum
    
    def query_arrival_rate_comparison(self, entity_name: str):
        print(f"\n{'='*80}")
        print(f"QUERY: Arrival Rate (λ) - {entity_name}")
        print(f"{'='*80}\n")
        
        mentions = self.db.get_entity_mentions_timeseries(entity_name)
        
        if not mentions:
            print(f"❌ No data found for entity: {entity_name}")
            return None
        
        momentum = self.analyzer.analyze_entity_momentum(entity_name, mentions)
        
        last_24_rate = momentum['last_24hrs'] / 24.0
        prev_days_rate = momentum['previous_days'] / (3.0 * 24.0)
        
        print(f"Entity: {entity_name}")
        print(f"\nArrival Rate (λ - mentions per hour):")
        print(f"  Today (last 24h):   λ = {last_24_rate:.4f} mentions/hour")
        print(f"  Previous (days 2-4): λ = {prev_days_rate:.4f} mentions/hour")
        print(f"\n  Rate Change: {((last_24_rate - prev_days_rate) / prev_days_rate * 100) if prev_days_rate > 0 else 0:.2f}%")
        
        if momentum['velocity'] > 0:
            print(f"\n  ✅ ACCELERATING - Mention rate increasing")
        elif momentum['velocity'] < 0:
            print(f"\n  ⚠️  DECELERATING - Mention rate decreasing")
        else:
            print(f"\n  ⚪ STABLE - Mention rate steady")
        
        print(f"\n  Velocity: {momentum['velocity']:+d}")
        print(f"  Acceleration: {momentum['acceleration']:+d}")
        print(f"  Momentum Score: {momentum['momentum_score']:+.2f}")
        
        return {
            "entity": entity_name,
            "lambda_today": last_24_rate,
            "lambda_previous": prev_days_rate,
            "velocity": momentum['velocity'],
            "acceleration": momentum['acceleration'],
            "momentum": momentum['momentum_score']
        }
    
    def generate_llm_symbolic_context(self):
        print(f"\n{'='*80}")
        print(f"SYMBOLIC CONTEXT for LLM (Dynamic World Model)")
        print(f"{'='*80}\n")
        
        momentum_data = self.get_all_momentum_data()
        
        hot = [e for e in momentum_data if e["trend"] == "hot"][:10]
        cooling = [e for e in momentum_data if e["trend"] == "cooling"][:10]
        stable = [e for e in momentum_data if e["trend"] == "stable"][:10]
        
        context = {
            "timestamp": "2024-12-21",
            "entities": {
                "hot": [
                    {
                        "name": e["entity"],
                        "lambda": e["last_24hrs"] / 24.0,
                        "velocity": e["velocity"],
                        "acceleration": e["acceleration"],
                        "momentum": e["momentum_score"]
                    } for e in hot
                ],
                "cooling": [
                    {
                        "name": e["entity"],
                        "lambda": e["last_24hrs"] / 24.0,
                        "velocity": e["velocity"],
                        "acceleration": e["acceleration"],
                        "momentum": e["momentum_score"]
                    } for e in cooling
                ],
                "stable": [
                    {
                        "name": e["entity"],
                        "lambda": e["last_24hrs"] / 24.0,
                        "velocity": e["velocity"],
                        "acceleration": e["acceleration"],
                        "momentum": e["momentum_score"]
                    } for e in stable
                ]
            }
        }
        
        print("SYMBOLIC REPRESENTATION:")
        print("=" * 60)
        print("\n🔥 HOT (Accelerating λ):")
        for e in context["entities"]["hot"]:
            print(f"  {e['name']:25s} λ={e['lambda']:6.4f}/h  v={e['velocity']:+4d}  a={e['acceleration']:+4d}  μ={e['momentum']:+7.2f}")
        
        print("\n❄️  COOLING (Decelerating λ):")
        for e in context["entities"]["cooling"]:
            print(f"  {e['name']:25s} λ={e['lambda']:6.4f}/h  v={e['velocity']:+4d}  a={e['acceleration']:+4d}  μ={e['momentum']:+7.2f}")
        
        print("\n⚪ STABLE (Constant λ):")
        for e in context["entities"]["stable"][:5]:
            print(f"  {e['name']:25s} λ={e['lambda']:6.4f}/h  v={e['velocity']:+4d}  a={e['acceleration']:+4d}  μ={e['momentum']:+7.2f}")
        
        print("\n" + "=" * 60)
        print("\nλ = arrival rate (mentions/hour)")
        print("v = velocity (daily change)")
        print("a = acceleration (rate of change)")
        print("μ = momentum (composite score)")
        
        return context
    
    def close(self):
        self.db.close()


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python query_trends.py hot                    # Show hot entities")
        print("  python query_trends.py cooling                # Show cooling entities")
        print("  python query_trends.py type PERSON            # Show entities by type")
        print("  python query_trends.py entity 'Donald Trump'  # Show entity detail")
        print("  python query_trends.py lambda 'Tesla'         # Show arrival rate")
        print("  python query_trends.py llm                    # Generate LLM context")
        sys.exit(1)
    
    query = TrendQuery()
    
    command = sys.argv[1].lower()
    
    try:
        if command == "hot":
            query.query_hot_entities(limit=20)
        elif command == "cooling":
            query.query_cooling_entities(limit=20)
        elif command == "type":
            entity_type = sys.argv[2] if len(sys.argv) > 2 else ""
            query.query_by_entity_type(entity_type)
        elif command == "entity":
            if len(sys.argv) < 3:
                print("Error: Please specify entity name")
                sys.exit(1)
            entity_name = " ".join(sys.argv[2:])
            query.query_entity_detail(entity_name)
        elif command == "lambda":
            if len(sys.argv) < 3:
                print("Error: Please specify entity name")
                sys.exit(1)
            entity_name = " ".join(sys.argv[2:])
            query.query_arrival_rate_comparison(entity_name)
        elif command == "llm":
            query.generate_llm_symbolic_context()
        else:
            print(f"Unknown command: {command}")
            sys.exit(1)
    finally:
        query.close()


if __name__ == "__main__":
    main()
