from neo4j import GraphDatabase
from typing import List, Dict, Optional
from datetime import datetime
import json
import re


class KnowledgeGraphDB:
    def __init__(self, uri: str, user: str, password: str):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
    
    @staticmethod
    def normalize_entity(entity_name: str) -> str:
        normalized = entity_name.strip()
        normalized = re.sub(r"'s$", "", normalized)
        normalized = re.sub(r"'$", "", normalized)
        return normalized

    def close(self):
        self.driver.close()

    def create_schema(self):
        with self.driver.session() as session:
            session.run(
                """
                CREATE CONSTRAINT entity_name IF NOT EXISTS
                FOR (e:Entity) REQUIRE e.name IS UNIQUE
                """
            )

            session.run(
                """
                CREATE CONSTRAINT article_url IF NOT EXISTS
                FOR (a:Article) REQUIRE a.url IS UNIQUE
                """
            )

            session.run(
                """
                CREATE INDEX entity_type IF NOT EXISTS
                FOR (e:Entity) ON (e.type)
                """
            )

            session.run(
                """
                CREATE INDEX mention_timestamp IF NOT EXISTS
                FOR ()-[m:MENTIONED_IN]->() ON (m.timestamp)
                """
            )

        print("✓ Neo4j schema created successfully")

    def insert_article(self, article: Dict):
        with self.driver.session() as session:
            session.run(
                """
                MERGE (a:Article {url: $url})
                SET a.title = $title,
                    a.published_date = datetime($published_date),
                    a.source = $source,
                    a.content = $content
                """,
                url=article["url"],
                title=article["title"],
                published_date=article["published_date"],
                source=article.get("source", "CNN"),
                content=article.get("content", ""),
            )

    def insert_entity_mention(self, entity: Dict, article_url: str, published_date: str):
        normalized_name = self.normalize_entity(entity["text"])
        
        with self.driver.session() as session:
            session.run(
                """
                MERGE (e:Entity {name: $name})
                SET e.type = $type,
                    e.last_seen = datetime($last_seen)
                WITH e
                MATCH (a:Article {url: $article_url})
                MERGE (e)-[m:MENTIONED_IN]->(a)
                SET m.timestamp = datetime($timestamp)
                """,
                name=normalized_name,
                type=entity["label"],
                last_seen=published_date,
                article_url=article_url,
                timestamp=published_date,
            )

    def insert_articles_with_entities(self, articles: List[Dict]):
        print(f"\nInserting {len(articles)} articles into Neo4j...")

        for i, article in enumerate(articles):
            self.insert_article(article)

            for entity in article.get("entities", []):
                self.insert_entity_mention(
                    entity, article["url"], article["published_date"]
                )

            if (i + 1) % 10 == 0:
                print(f"  Processed {i + 1}/{len(articles)} articles")

        print("✓ All articles and entities inserted")

    def get_entity_mentions_timeseries(
        self, entity_name: str, start_date: str = "", end_date: str = ""
    ) -> List[Dict]:
        with self.driver.session() as session:
            query = """
            MATCH (e:Entity {name: $entity_name})-[m:MENTIONED_IN]->(a:Article)
            WHERE ($start_date = '' OR a.published_date >= datetime($start_date))
            AND ($end_date = '' OR a.published_date <= datetime($end_date))
            RETURN a.published_date as timestamp, a.title as article_title, a.url as article_url
            ORDER BY timestamp
            """
            result = session.run(
                query, entity_name=entity_name, start_date=start_date, end_date=end_date
            )
            return [dict(record) for record in result]

    def get_top_entities(self, limit: int = 100) -> List[Dict]:
        with self.driver.session() as session:
            result = session.run(
                """
                MATCH (e:Entity)-[m:MENTIONED_IN]->(a:Article)
                RETURN e.name as entity, e.type as type, count(m) as mentions
                ORDER BY mentions DESC
                LIMIT $limit
                """,
                limit=limit,
            )
            return [dict(record) for record in result]

    def get_latest_article_timestamp(self) -> Optional[datetime]:
        """Get timestamp of the most recent article in the database"""
        with self.driver.session() as session:
            result = session.run(
                """
                MATCH (a:Article)
                RETURN a.published_date as timestamp
                ORDER BY timestamp DESC
                LIMIT 1
                """
            )
            record = result.single()
            if record and record["timestamp"]:
                # Convert Neo4j DateTime to Python datetime
                neo4j_dt = record["timestamp"]
                return neo4j_dt.to_native() if hasattr(neo4j_dt, 'to_native') else neo4j_dt
            return None
    
    def get_article_counts_by_window(self, time_windows_hours: Dict[str, int]) -> Dict[str, int]:
        """Get count of articles in each time window"""
        with self.driver.session() as session:
            article_counts = {}
            for window_name, hours_back in time_windows_hours.items():
                query = """
                MATCH (a:Article)
                WHERE a.published_date >= datetime() - duration({hours: $hours})
                RETURN count(a) as count
                """
                result = session.run(query, hours=hours_back)
                record = result.single()
                article_counts[window_name] = record["count"] if record else 0
            return article_counts
    
    def get_entity_velocity(self, time_windows: List[int]) -> Dict:
        with self.driver.session() as session:
            results = {}
            for window_minutes in time_windows:
                query = f"""
                MATCH (e:Entity)-[m:MENTIONED_IN]->(a:Article)
                WHERE a.published_date >= datetime() - duration({{minutes: {window_minutes}}})
                RETURN e.name as entity, e.type as type, count(m) as mentions
                ORDER BY mentions DESC
                LIMIT 50
                """
                result = session.run(query)
                results[f"{window_minutes}min"] = [dict(record) for record in result]
            return results

    def execute_query(self, query: str, params: Dict = {}) -> List[Dict]:
        with self.driver.session() as session:
            result = session.run(query, params)
            return [dict(record) for record in result]

    def clear_database(self):
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        print("✓ Database cleared")
    
    def merge_duplicate_entities(self):
        with self.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity)
                WHERE e.name ENDS WITH "'s" OR e.name ENDS WITH "'"
                WITH e, 
                     CASE 
                         WHEN e.name ENDS WITH "'s" THEN substring(e.name, 0, size(e.name) - 2)
                         WHEN e.name ENDS WITH "'" THEN substring(e.name, 0, size(e.name) - 1)
                         ELSE e.name
                     END as normalized_name
                WITH normalized_name, collect(e) as duplicates
                WHERE size(duplicates) > 0
                RETURN normalized_name, duplicates
            """)
            
            merge_count = 0
            for record in result:
                normalized_name = record["normalized_name"]
                duplicates = record["duplicates"]
                
                session.run("""
                    MERGE (target:Entity {name: $normalized_name})
                    WITH target
                    MATCH (duplicate:Entity)
                    WHERE duplicate.name IN $duplicate_names AND duplicate.name <> $normalized_name
                    WITH target, duplicate
                    MATCH (duplicate)-[old_rel:MENTIONED_IN]->(a:Article)
                    MERGE (target)-[new_rel:MENTIONED_IN]->(a)
                    SET new_rel.timestamp = old_rel.timestamp,
                        target.type = COALESCE(target.type, duplicate.type),
                        target.last_seen = CASE 
                            WHEN target.last_seen IS NULL THEN duplicate.last_seen
                            WHEN duplicate.last_seen IS NULL THEN target.last_seen
                            WHEN duplicate.last_seen > target.last_seen THEN duplicate.last_seen
                            ELSE target.last_seen
                        END
                    DELETE old_rel
                    WITH target, duplicate
                    DETACH DELETE duplicate
                """,
                normalized_name=normalized_name,
                duplicate_names=[dup["name"] for dup in duplicates]
                )
                merge_count += len(duplicates)
            
            print(f"✓ Merged {merge_count} duplicate entities with possessive forms")
            return merge_count


if __name__ == "__main__":
    import os
    from dotenv import load_dotenv

    load_dotenv()

    db = KnowledgeGraphDB(
        uri=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        user=os.getenv("NEO4J_USER", "neo4j"),
        password=os.getenv("NEO4J_PASSWORD", "password"),
    )

    db.create_schema()
    db.close()
