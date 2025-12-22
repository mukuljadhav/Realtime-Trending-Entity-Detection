import spacy
import json
from typing import List, Dict, Set
from collections import defaultdict
from datetime import datetime
from tqdm import tqdm


class EntityExtractor:
    def __init__(self, model_name: str = "en_core_web_lg"):
        print(f"Loading spaCy model: {model_name}")
        self.nlp = spacy.load(model_name)
        
        # Only keep entity types that represent real-world entities of interest
        # Exclude temporal, numeric, and linguistic constructs
        self.entity_types = [
            "PERSON",         # People, including fictional
            "ORG",            # Companies, agencies, institutions
            "GPE",            # Countries, cities, states
            "LOC",            # Non-GPE locations, mountain ranges, bodies of water
            "EVENT",          # Named hurricanes, battles, wars, sports events
            "PRODUCT",        # Objects, vehicles, foods, etc. (not services)
            "WORK_OF_ART",    # Titles of books, songs, movies
            "LAW",            # Named documents made into laws
            "NORP",           # Nationalities or religious or political groups
            "FAC",            # Buildings, airports, highways, bridges
        ]

    def normalize_entity(self, text: str) -> str:
        """
        Normalize entity text by removing possessive forms and cleaning up.
        """
        text = text.strip()
        
        if text.endswith("'s"):
            text = text[:-2]
        elif text.endswith("'"):
            text = text[:-1]
        
        return text
    
    def extract_entities(self, text: str) -> List[Dict]:
        """
        Extract named entities using spaCy NER.
        
        Focuses on semantic entities (people, places, organizations, events)
        rather than temporal/numeric metadata.
        """
        doc = self.nlp(text)
        entities = []

        for ent in doc.ents:
            if ent.label_ in self.entity_types:
                entity_text = ent.text.strip()
                
                if len(entity_text) < 2:
                    continue
                
                normalized_text = self.normalize_entity(entity_text)
                
                entities.append(
                    {
                        "text": normalized_text,
                        "label": ent.label_,
                        "start": ent.start_char,
                        "end": ent.end_char,
                    }
                )

        return entities

    def process_articles(self, articles: List[Dict]) -> List[Dict]:
        print(f"\nProcessing {len(articles)} articles for entity extraction...")
        processed = []

        for article in tqdm(articles, desc="Extracting entities"):
            full_text = f"{article['title']} {article.get('content', '')}"

            entities = self.extract_entities(full_text)

            article_with_entities = article.copy()
            article_with_entities["entities"] = entities
            article_with_entities["entity_count"] = len(entities)

            processed.append(article_with_entities)

        return processed

    def get_entity_statistics(self, processed_articles: List[Dict]) -> Dict:
        entity_mentions: Dict[str, Dict] = {}

        for article in processed_articles:
            article_url = article["url"]
            for entity in article["entities"]:
                entity_text = entity["text"]
                if entity_text not in entity_mentions:
                    entity_mentions[entity_text] = {
                        "count": 0,
                        "type": entity["label"],
                        "articles": [],
                    }
                entity_mentions[entity_text]["count"] += 1
                entity_mentions[entity_text]["articles"].append(
                    {
                        "url": article_url,
                        "published_date": article["published_date"],
                        "title": article["title"],
                    }
                )

        sorted_entities = sorted(
            entity_mentions.items(), key=lambda x: x[1]["count"], reverse=True
        )

        return {
            "total_unique_entities": len(entity_mentions),
            "entities": dict(sorted_entities[:100]),
            "entity_types": self._count_by_type(entity_mentions),
        }

    def _count_by_type(self, entity_mentions: Dict) -> Dict:
        type_counts = defaultdict(int)
        for entity_data in entity_mentions.values():
            type_counts[entity_data["type"]] += 1
        return dict(type_counts)

    def save_to_json(self, data: Dict, filename: str):
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"\nSaved data to {filename}")

    def run(self, input_file: str, output_file: str = ""):
        if not output_file:
            output_file = f"data/processed/entities_{datetime.now().strftime('%Y%m%d')}.json"

        with open(input_file, "r", encoding="utf-8") as f:
            articles = json.load(f)

        processed_articles = self.process_articles(articles)

        stats = self.get_entity_statistics(processed_articles)
        print(f"\n✓ Extracted {stats['total_unique_entities']} unique entities")
        print(f"  Entity types: {stats['entity_types']}")

        output_data = {"articles": processed_articles, "statistics": stats}

        self.save_to_json(output_data, output_file)

        return output_data


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python entity_extractor.py <input_json_file>")
        sys.exit(1)

    extractor = EntityExtractor()
    extractor.run(sys.argv[1])
