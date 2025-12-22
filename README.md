# Real-Time Trending Entity Detection System

A **dynamic knowledge graph** that identifies trending entities in news using arrival rates (λ), velocity, and acceleration.

---

## 🎯 What This System Does

This system detects **what's trending in real-time** by tracking entity mentions like traffic on a highway: measuring arrival rate (λ), whether traffic is speeding up (velocity), and if acceleration is increasing or decreasing.

Instead of simple counts ("Tesla mentioned 10 times"), it calculates:
- **λ (lambda)**: How often is Tesla mentioned per hour? (0.25/hour = once every 4 hours)
- **Velocity (v)**: Is the mention rate increasing or decreasing?
- **Acceleration (a)**: Is the trend speeding up (🔴 HOT) or slowing down (🔵 COOLING)?

**Key Innovation:** Uses **relative timestamps** where the latest article = "now", enabling realistic trend simulation even with historical data.

---

## 🚀 Quick Start

### Prerequisites
- Docker (for Neo4j)
- Python 3.8+
- 4-8GB RAM

### Installation

```bash
# 1. Clone and setup
git clone <your-repo-url>
cd kg
chmod +x setup.sh
./setup.sh

# 2. Install Python dependencies
pip install -r requirements.txt
python -m spacy download en_core_web_lg

# 3. Configure environment (already set in .env)
cat .env
# NEO4J_URI=bolt://localhost:7687
# LOOKBACK_DAYS=4
# MIN_MENTIONS=3
# ACCELERATION_THRESHOLD=0.05

# 4. Run the pipeline
python pipeline.py
```

**Setup script automatically:**
- Starts Neo4j with Docker
- Creates database schema
- Installs Ollama (for news generation)
- Pulls llama3.2 model

**First run:** Scrapes articles (5-10 minutes)  
**Subsequent runs:** Uses cache if data < 6 hours old (instant!)

---

## 📊 Understanding the Output

### Example Output
```
================================================================================
TRENDING ENTITIES SUMMARY (Arrival Rate Methodology)
================================================================================

📅 Reference Time: 2025-12-21 13:30:00 (latest article)
   All calculations relative to this timestamp

🔥 HOT Entities (Accelerating - 3 total):
  1. Tesla                          | λ=0.2500/h | v=+0.2083 | a=+0.4167 | μ=1.7083
  2. Elon Musk                      | λ=0.1667/h | v=+0.1250 | a=+0.2500 | μ=0.9167
  3. Ukraine                        | λ=0.0833/h | v=+0.0417 | a=+0.0833 | μ=0.2917

❄️ COOLING Entities (Decelerating - 2 total):
  1. Biden                          | λ=0.0417/h | v=-0.0833 | a=-0.2083 | μ=-0.7500
  2. COVID-19                       | λ=0.0208/h | v=-0.1667 | a=-0.3750 | μ=-1.4167

⚪ STABLE Entities (Steady - 12 total):
  1. China                          | λ=0.1250/h | v=+0.0208 | a=+0.0104 | μ=0.1771
  ...
```

### What the Metrics Mean

#### **λ (Lambda) - Arrival Rate**
*How often is this entity mentioned?*

- **λ = 0.5** → Mentioned once every 2 hours
- **λ = 2.0** → Mentioned twice per hour  
- **λ = 0.01** → Mentioned once every 100 hours (very rare)

**Formula:** `λ = mentions / hours in window`

#### **v (Velocity) - Rate of Change**
*Is the mention rate increasing or decreasing?*

- **v = +0.2** → Gaining 0.2 mentions/hour per day (speeding up)
- **v = -0.5** → Losing 0.5 mentions/hour per day (slowing down)
- **v ≈ 0** → Steady state (no acceleration)

**Formula:** `v = λ_today - λ_yesterday`

#### **a (Acceleration) - Momentum**
*Is the trend speeding up or slowing down?*

- **a > 0** → **Accelerating** (gaining momentum) 🔴 HOT
- **a < 0** → **Decelerating** (losing momentum) 🔵 COOLING
- **a ≈ 0** → Constant velocity (stable trend) ⚪ STABLE

**Formula:** `a = velocity_today - velocity_yesterday`

#### **μ (Mu) - Momentum Score**
*Composite metric for ranking trending entities*

**Formula:** `μ = λ + (2 × v) + (3 × a)`

Weights: Acceleration matters most, then velocity, then current rate.

---

## 🎬 Interactive Demo

### Scenario: Make Any Entity Trending

**Step 1: Show Baseline**
```bash
python pipeline.py
# Note: Tesla is INACTIVE or COOLING
```

**Step 2: Generate Breaking News**
```bash
python generate_news.py \
  --entities "Tesla,Elon Musk" \
  --count 6 \
  --inject \
  --analyze
```

**What happens:**
1. LLM generates 6 realistic news articles about Tesla & Elon Musk
2. Articles spread over last 24 hours (simulates real publishing)
3. Entities extracted using spaCy NER
4. Articles injected into Neo4j knowledge graph
5. Momentum recalculated instantly
6. Tesla goes from **INACTIVE** → **🔴 HOT**

**Step 3: See the Change**
```
BEFORE:
  Tesla: λ=0.0000/h  v=0.0000  a=0.0000  →  INACTIVE

AFTER:
  Tesla: λ=0.2500/h  v=+0.2083 a=+0.4167 →  🔴 HOT

Why?
- Period 0 (now):       6 mentions in 24h = 0.2500/h
- Period 1 (yesterday): 0 mentions in 24h = 0.0000/h
- Period 2 (2 days ago): 0 mentions in 24h = 0.0000/h

velocity = 0.2500 - 0.0000 = +0.2500
prev_velocity = 0.0000 - 0.0000 = 0.0000
acceleration = 0.2500 - 0.0000 = +0.2500

a (0.2500) > threshold (0.05) → 🔴 HOT
```

**Step 4: Visualize**
```bash
open data/visualizations/dashboard_*.html
```

**Visualization shows:**
- 🔴 **RED nodes** = HOT (Tesla, Elon Musk)
- 🔵 **BLUE nodes** = COOLING (older news fading)
- ⚪ **GRAY nodes** = STABLE entities
- **Node size** = λ (larger = mentioned more often)

---

## 🧮 How It Works: The Math Explained

### Core Problem: Why Arrival Rates?

**Traditional approach (WRONG):**
```
Day 1: 5 mentions → "Trending!"
Day 2: 10 mentions → "Even hotter!"
```

**Problem:** What if Day 2 had 2x more articles published?
- Day 1: 5 mentions in 20 articles (25% mention rate)
- Day 2: 10 mentions in 80 articles (12.5% mention rate)
- **Day 2 is actually COOLING, not heating up!**

**Our approach (CORRECT):**
```
λ₁ = 5 mentions / 24 hours = 0.21/hour
λ₂ = 10 mentions / 24 hours = 0.42/hour
velocity = 0.42 - 0.21 = +0.21 → Trending UP ✅
```

### Time Windows

The system uses **3 consecutive 24-hour periods** for physics calculations:

```
Reference Time: 2025-12-21 13:30:00 (latest article timestamp)

Period 0 (Today):       [13:30:00, 12/20 13:30]  →  λ₀
Period 1 (Yesterday):   [12/20 13:30, 12/19 13:30]  →  λ₁
Period 2 (2 Days Ago):  [12/19 13:30, 12/18 13:30]  →  λ₂
```

**Why relative timestamps?**
- Latest article = "current time"
- Enables **simulated real-time** even with old data
- Demo-friendly: inject article → see instant trends

### Calculation Example: Ukraine

**Raw Data:**
```
Period 0 (last 24h):       6 mentions
Period 1 (24-48h ago):     2 mentions
Period 2 (48-72h ago):     0 mentions
```

**Step 1: Calculate Arrival Rates (λ)**
```
λ₀ = 6 / 24 = 0.2500 mentions/hour
λ₁ = 2 / 24 = 0.0833 mentions/hour
λ₂ = 0 / 24 = 0.0000 mentions/hour
```

**Step 2: Calculate Velocity (v)**
```
v₀ = λ₀ - λ₁ = 0.2500 - 0.0833 = +0.1667 mentions/hour per day
v₁ = λ₁ - λ₂ = 0.0833 - 0.0000 = +0.0833 mentions/hour per day
```

**Step 3: Calculate Acceleration (a)**
```
a = v₀ - v₁ = 0.1667 - 0.0833 = +0.0833 mentions/hour²
```

**Step 4: Classify Trend**
```
threshold = 0.05 mentions/hour²  (from .env)

a = +0.0833 > +0.05  →  🔥 HOT

Interpretation: Ukraine is accelerating (mentions increasing faster each day)
```

### Classification Logic

```python
if λ == 0:
    return "INACTIVE"      # ⚫ Not mentioned
elif a > threshold:
    return "HOT"           # 🔴 Accelerating
elif a < -threshold:
    return "COOLING"       # 🔵 Decelerating
else:
    return "STABLE"        # ⚪ Constant velocity
```

---

## 🛠️ Advanced Usage

### Generate News About Any Topic

```bash
# Tech news
python generate_news.py \
  --entities "Apple,Tim Cook,iPhone" \
  --count 8 \
  --inject --analyze

# Political news
python generate_news.py \
  --entities "Biden,Trump,Congress" \
  --count 10 \
  --inject --analyze

# Space news
python generate_news.py \
  --entities "NASA,SpaceX,Mars" \
  --count 12 \
  --inject --analyze
```

### Batch Injection

```bash
# Make multiple entities trend at once
python generate_news.py \
  --entities "Tesla,Biden,Ukraine,Apple" \
  --count 10 \
  --inject --analyze
```

### Query Specific Entities

```bash
# See all trending entities
python src/analysis/query_trends.py hot

# See cooling entities
python src/analysis/query_trends.py cooling

# Deep dive on specific entity
python src/analysis/query_trends.py entity "Tesla"
```

### Adjust Sensitivity

Edit `.env`:
```bash
# Make system more sensitive (detect weaker trends)
ACCELERATION_THRESHOLD=0.01

# Make system stricter (only strong trends)
ACCELERATION_THRESHOLD=0.10

# Recommended for news monitoring
ACCELERATION_THRESHOLD=0.05  ✅
```

---

## 📁 Project Structure

```
kg/
├── setup.sh                           # Docker + Neo4j setup
├── pipeline.py                        # Main: scrape → analyze → visualize
├── generate_news.py                   # LLM-powered news generator
│   ├── analysis/
│   │   ├── query_trends.py            # CLI query interface
├── .env                               # Configuration
│
├── src/
│   ├── scraper/bloomberg_scraper.py   # RSS feed scraper
│   ├── ner/entity_extractor.py        # spaCy NER (17 entity types)
│   ├── db/neo4j_client.py             # Neo4j operations
│   ├── analysis/entity_momentum.py    # λ, v, a calculations
│   └── visualization/pulse_graph.py   # Plotly dashboards
│
└── data/
    ├── raw/                           # Scraped articles (cached)
    ├── processed/                     # Extracted entities + momentum
    └── visualizations/                # HTML dashboards
```

---

## 🗂️ Neo4j Knowledge Graph

**Access Neo4j Browser:** http://localhost:7474  
**Credentials:** `neo4j` / `knowledge_graph_2025`

### Graph Schema

```
(:Article {title, url, published_date})
    -[:MENTIONED_IN]->
(:Entity {name, type, first_seen, last_seen})
```

**Entity Types (17 total):**
- PERSON (Elon Musk, Biden)
- ORG (Tesla, Apple, SpaceX)
- GPE (United States, China)
- MONEY ($100M, €50B)
- DATE (Monday, Dec 21)
- And 12 more...

### Useful Cypher Queries

**See trending entities:**
```cypher
MATCH (e:Entity)-[m:MENTIONED_IN]->(a:Article)
WHERE a.published_date >= datetime() - duration({hours: 24})
RETURN e.name, e.type, count(m) as mentions
ORDER BY mentions DESC
LIMIT 20
```

**Entity mention timeline:**
```cypher
MATCH (e:Entity {name: "Tesla"})-[:MENTIONED_IN]->(a:Article)
RETURN a.published_date as date, a.title
ORDER BY date DESC
```

**Articles in last 24 hours:**
```cypher
MATCH (a:Article)
WHERE a.published_date >= datetime() - duration({hours: 24})
RETURN count(a) as article_count
```

---

## 📈 Visualizations

After running `pipeline.py`, open:
- `data/visualizations/complete_dashboard_*.html` - Interactive Plotly dashboard with 3 graphs

### Dashboard Layout

The dashboard contains **3 interactive graphs** that provide comprehensive momentum analysis:

#### **Graph 1: Trend Direction (Top Row - Full Width)**
- **Type:** Horizontal bar chart
- **Purpose:** Shows the change in arrival rate (Δλ) from 2 days ago to today
- **X-axis:** Change in λ (mentions/hour) - can be positive (accelerating) or negative (decelerating)
- **Y-axis:** Entity names sorted by change magnitude
- **Colors:**
  - 🔴 **Hot (Red):** Entities with positive acceleration (speeding up)
  - 🔵 **Cooling (Blue):** Entities with negative acceleration (slowing down)
  - ⚪ **Stable (Gray):** Entities with near-zero acceleration (steady state)
- **Key Insight:** Entities on the right (positive change) are gaining momentum; entities on the left (negative change) are losing momentum
- **Example:** If "Tesla" shows +0.25, it means Tesla's mention rate increased by 0.25 mentions/hour compared to 2 days ago

#### **Graph 2: Arrival Rate Over Time (Bottom Left - 70% Width)**
- **Type:** Grouped bar chart
- **Purpose:** Tracks top 15 entities across 3 time periods to visualize momentum evolution
- **X-axis:** Entity names (top 15 by momentum score)
- **Y-axis:** Arrival rate λ (mentions per hour)
- **Bar Groups:** Each entity has 3 bars representing:
  - **Gray Bar:** λ from 2 days ago
  - **Orange Bar:** λ from yesterday
  - **Cyan Bar:** λ from today
- **Key Insight:** Compare bar heights within each entity to see if mentions are increasing (rising bars) or decreasing (falling bars)
- **Example:** If Tesla shows bars [0.10, 0.20, 0.35], it's clearly accelerating over time

#### **Graph 3: Trend Distribution (Bottom Right - 30% Width)**
- **Type:** Pie chart
- **Purpose:** Shows the overall distribution of trend categories
- **Segments:**
  - 🔴 **Hot:** Percentage of entities with positive acceleration
  - 🔵 **Cooling:** Percentage of entities with negative acceleration
  - ⚪ **Stable:** Percentage of entities with steady trends
- **Key Insight:** Gives a high-level snapshot of the news landscape (e.g., "60% of entities are HOT")
- **Example:** If the pie shows 70% Hot, 20% Stable, 10% Cooling, most entities are accelerating

### How to Use the Dashboard

1. **Identify Breaking Trends:** Look at Graph 1 for entities with large positive bars (far right)
2. **Verify Momentum:** Check Graph 2 to see if the entity's bars are consistently rising
3. **Context:** Graph 3 shows whether the overall news landscape is heating up or cooling down
4. **Interactive:** Hover over any element to see detailed metrics (λ, v, a, μ)

### Legend Explanation
- **Located at bottom:** Shows color mapping for trend categories (Hot, Cooling, Stable)
- **Additional info for Graph 2:** Shows time period labels (2 days ago, Yesterday, Today)

---

## 🧠 Integration with LLMs

### Generate Symbolic Context for LLMs

```bash
python src/analysis/query_trends.py llm > world_state.txt
```

**Output:**
```
SYMBOLIC REPRESENTATION:
==================================================
🔥 HOT (Accelerating):
  Tesla      λ=0.2500/h  v=+0.2083  a=+0.4167
  Ukraine    λ=0.0833/h  v=+0.0417  a=+0.0833

❄️ COOLING (Decelerating):
  Biden      λ=0.0417/h  v=-0.0833  a=-0.2083

⚪ STABLE:
  China      λ=0.1250/h  v=+0.0208  a=+0.0104
==================================================
```

### Use in LLM Prompts

```python
import subprocess

symbolic_context = subprocess.run(
    ["python", "src/analysis/query_trends.py", "llm"],
    capture_output=True,
    text=True
).stdout

prompt = f"""
{symbolic_context}

Based on this momentum analysis, what are the top 3 trending topics?
Explain why they're accelerating.
"""

response = your_llm.query(prompt)
```

**Why this works:**
- **Quantitative:** λ, v, a are objective metrics (not subjective)
- **Compact:** Small token footprint for LLM context
- **Time-aware:** Reflects real-time trends (not training data)
- **Symbolic:** Physics-based representation grounded in data

---

## ⚙️ Configuration Parameters

### `.env` Settings

```bash
# Neo4j connection
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=knowledge_graph_2025

# Analysis parameters
LOOKBACK_DAYS=4              # How far back to scrape (RSS limit: ~4 days)
MIN_MENTIONS=3               # Filter entities with < 3 mentions (noise)
ACCELERATION_THRESHOLD=0.05  # Hot/Cooling classification cutoff
```

### Threshold Tuning Guide

| Value | Sensitivity | Use Case |
|-------|-------------|----------|
| 0.01  | Very sensitive | Catch weak signals, more false positives |
| 0.05  | Balanced ✅ | General news monitoring (recommended) |
| 0.10  | Moderate | Filter noise, focus on strong trends |
| 0.20  | Strict | Only major breaking news |

**When to adjust:**
- **News monitoring:** 0.05 (balanced)
- **Breaking news alerts:** 0.01-0.02 (catch early)
- **Research/analysis:** 0.10+ (high certainty)

---

## 🚨 Troubleshooting

### Neo4j Won't Start

```bash
# Check if running
docker ps | grep neo4j

# Restart
docker-compose down
docker-compose up -d

# Check logs
docker-compose logs -f neo4j
```

### No Articles Scraped

- Check internet connection
- Bloomberg RSS may be temporarily down
- RSS feeds limited to ~4 days of history

### No HOT Entities Detected

```bash
# Option 1: Lower threshold
# Edit .env: ACCELERATION_THRESHOLD=0.01

# Option 2: Generate breaking news
python generate_news.py \
  --entities "Tesla" \
  --count 8 \
  --inject --analyze
```

### spaCy Model Missing

```bash
python -m spacy download en_core_web_lg
```

### Ollama Not Working

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull model
ollama pull llama3.2

# Test
ollama run llama3.2 "Hello"
```

---

## 🎓 Key Concepts for Non-Technical Users

### Understanding the Traffic Analogy

Think of it like **traffic on a highway:**
- **λ (arrival rate):** How many cars pass per hour?
- **Velocity:** Is traffic speeding up or slowing down?
- **Acceleration:** Is the change in traffic speed increasing?

**In our system:**
- Cars = Entity mentions in news articles
- Highway = News stream over time
- λ = How often is Tesla mentioned per hour?

### Why Not Just Count Mentions?

**Bad approach:**
```
Monday: 5 mentions → "Trending!"
Tuesday: 3 mentions → "Cooling!"
```

**Problem:** What if Monday had 10 articles but Tuesday had only 4 articles?
- Monday: 5/10 = 50% mention rate
- Tuesday: 3/4 = 75% mention rate
- **Tuesday is actually hotter!** ✅

**Our approach:** Always normalize by time (hours) to get true arrival rate.

### What's the "Reference Time"?

The system pretends the **latest article is "right now"** for two reasons:
1. **Demo-friendly:** Inject old article → still shows as trending
2. **Realistic:** Simulates real-time even with historical data

Example:
```
Latest article: 2025-12-20 10:00 AM
System treats this as "now"
All calculations relative to this timestamp
```

---

## 🔄 Complete Workflow

### First-Time Setup
```bash
# 1. Setup infrastructure
./setup.sh
pip install -r requirements.txt
python -m spacy download en_core_web_lg

# 2. Run pipeline (scrapes Bloomberg)
python pipeline.py

# 3. Open visualization
open data/visualizations/dashboard_*.html
```

### Daily Usage
```bash
# Run pipeline (uses cache if < 6hrs old)
python pipeline.py

# Query specific trends
python src/analysis/query_trends.py hot
python src/analysis/query_trends.py entity "Tesla"
```

### Demo Workflow
```bash
# 1. Show baseline
python pipeline.py

# 2. Inject breaking news
python generate_news.py \
  --entities "Tesla,SpaceX" \
  --count 8 \
  --inject --analyze

# 3. See Tesla/SpaceX go HOT 🔴

# 4. Open visualization
open data/visualizations/dashboard_*.html
```

---

## 🚀 Future Enhancements

- [ ] **Real-time streaming** (Kafka/Redis pub/sub)
- [ ] **Multi-source aggregation** (Reuters, NYT, BBC)
- [ ] **Co-occurrence networks** (which entities appear together?)
- [ ] **Sentiment analysis** (positive/negative acceleration)
- [ ] **Event detection** (cluster related entities + spikes)
- [ ] **Historical playback** (replay past events)
- [ ] **WebSocket dashboard** (live updates)
- [ ] **Multi-language support** (non-English news)

---

## 📚 Technical Papers & References

**Concepts Used:**
- **Time-series Analysis:** Arrival rates with velocity & acceleration derivatives
- **Graph Databases:** Neo4j for entity relationships
- **Named Entity Recognition:** spaCy NER (17 entity types)
- **Neurosymbolic AI:** Symbolic knowledge + LLM reasoning

**Inspired By:**
- Statistical process control (SPC) in manufacturing
- Financial momentum indicators (RSI, MACD)
- Anomaly detection systems (Datadog, New Relic)

---

## 📄 License

MIT License - Free to use for research or commercial projects

---

## 🙏 Credits

**Technologies:**
- **Neo4j** - Graph database
- **spaCy** - Named Entity Recognition
- **Plotly** - Interactive visualizations
- **Ollama** - Local LLM inference
- **Bloomberg RSS** - News source

---

## 📞 Support

**Documentation:**
- `DEMO_GUIDE.md` - Detailed demo script
- `GENERATE_NEWS_GUIDE.md` - News generation guide
- `IMPLEMENTATION_SUMMARY.md` - Technical deep dive

**Issues?**
Open an issue on GitHub or contact the maintainers.

---

## 🎯 Quick Reference

### Essential Commands

```bash
# Setup
./setup.sh

# Run pipeline
python pipeline.py

# Generate & inject news
python generate_news.py --entities "Tesla" --count 6 --inject --analyze

# Query trends
python src/analysis/query_trends.py hot

# Visualize
open data/visualizations/dashboard_*.html

# Neo4j browser
open http://localhost:7474
```

### Key Metrics Cheatsheet

| Metric | Formula | Meaning |
|--------|---------|---------|
| **λ** | mentions/hour | How often mentioned? |
| **v** | λ₀ - λ₁ | Rate increasing/decreasing? |
| **a** | v₀ - v₁ | Speeding up/slowing down? |
| **μ** | λ + 2v + 3a | Overall momentum score |

### Trend Colors

- 🔴 **RED (HOT):** `a > +0.05` (accelerating)
- 🔵 **BLUE (COOLING):** `a < -0.05` (decelerating)
- ⚪ **GRAY (STABLE):** `-0.05 ≤ a ≤ +0.05` (steady)
- ⚫ **BLACK (INACTIVE):** `λ = 0` (not mentioned)

---

**🚀 You now have a complete physics-based trending entity detection system!**

Start by running `python pipeline.py` and watch the trends emerge.
