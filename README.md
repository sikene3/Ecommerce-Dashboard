

https://github.com/user-attachments/assets/96323c0f-8417-44c0-89ee-36db84c37c2b

# E-Commerce Data Lakehouse & Competitor Price Intelligence (Amazon vs. Walmart)

**A production-grade, serverless data pipeline that ingests, unifies, and matches competitor product catalogs — delivering real-time pricing intelligence for retail businesses.**

---

## Business Value (The "Why")

In today's hyper-competitive e-commerce landscape, pricing is the single most decisive factor in winning or losing a sale. Retailers and brands who lack visibility into competitor pricing are flying blind — overpricing drives customers away, while underpricing erodes margins.

This project solves that problem with a fully automated, AI-driven **Competitor Price Intelligence Platform** built on AWS serverless infrastructure. It continuously monitors product listings from Amazon and Walmart, unifies disparate data schemas, and uses **fuzzy entity resolution** to match identical products across stores — surfacing exact price differences at the SKU level.

### Key Business Outcomes

| Capability | Business Impact |
|---|---|
| **Automated Competitor Monitoring** | Eliminate manual price-checking. Know what your competitors charge, 24/7. |
| **AI-Powered Product Matching** | Fuzzy matching identifies the same laptop across Amazon and Walmart even when titles differ — no manual mapping required. |
| **Actionable Price Intelligence** | See exactly which store is cheaper per product, by how much, and filter by brand. |
| **Serverless & Scalable** | Zero infrastructure management. The pipeline scales from 100 to 100,000 products with no code changes. |
| **Executive-Ready Dashboards** | Interactive Streamlit dashboards with KPIs, donut charts, and scatter plots — ready for stakeholder presentations. |

**Target Clients:** Retail pricing teams, e-commerce aggregators, dropshippers, brand manufacturers monitoring MAP compliance, and marketplace sellers optimizing their listings.

---

## Data Architecture (The "How")

This project implements the **AWS Serverless Medallion Architecture** (Bronze → Silver → Gold), a battle-tested pattern for building scalable data lakehouses.

```
┌─────────────────────────────────────────────────────────────┐
│                     DATA LAKEHOUSE                          │
│                                                             │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐              │
│  │  BRONZE  │───▶│  SILVER  │───▶│   GOLD   │              │
│  │  (Raw)   │    │ (Clean)  │    │(Matched) │              │
│  └──────────┘    └──────────┘    └──────────┘              │
│       │               │               │                     │
│  Raw JSON from    Unified Schema   Entity Resolution        │
│  RapidAPI         Parquet Files    Fuzzy Matching           │
│                                                             │
│  Amazon API ──▶ S3 Bronze ──▶ S3 Silver ──▶ S3 Gold ──▶ UI │
│  Walmart API ──▶ S3 Bronze ──▶ S3 Silver ──▶ S3 Gold ──▶ UI │
│  Target API  ──▶ S3 Bronze                                  │
└─────────────────────────────────────────────────────────────┘
```

### Bronze Layer — Raw Data Ingestion

Three independent ingestion scripts (`amazon_ingestion.py`, `walmart_ingestion.py`, `target_ingestion.py`) fetch product data from RapidAPI endpoints and land raw JSON directly into the S3 Bronze bucket. Each script:

- Loads credentials from a `.env` file using `python-dotenv`
- Paginates through 20 pages of search results (with `time.sleep(2)` rate limiting)
- Aggregates all products into a single JSON payload
- Uploads to S3 with timestamped keys: `amazon/raw_laptops_YYYYMMDD_HHMM.json`

**Key Design Decisions:**
- **Idempotent writes:** Timestamped keys prevent overwrites and enable historical replay.
- **Resilient pagination:** If a page fails, the script logs the error and continues with previously fetched data rather than crashing.
- **No transformation at ingest:** Raw data is preserved exactly as received — critical for auditability and reprocessing.

### Silver Layer — Unified ETL & Schema Mapping

The `unified_etl.py` script reads the latest Bronze files for Amazon and Walmart, then transforms them into a single, clean schema:

| Source Column (Amazon) | Source Column (Walmart) | Unified Column |
|---|---|---|
| `asin` | `usItemId` / `id` | `product_id` |
| `product_title` | `name` | `title` |
| `product_price` | `price` | `price` |
| `product_star_rating` | `rating` | `rating` |
| *(hardcoded)* | *(hardcoded)* | `store` |

**Transformations applied:**
- Currency symbol stripping and numeric conversion for prices
- Rating normalization to float
- Null row removal (products without title or price are discarded)
- Output stored as **Parquet** (columnar, compressed) for query performance

### Gold Layer — AI-Driven Entity Resolution

The `gold_etl.py` script performs the most valuable step: **fuzzy product matching** across stores. Using the `thefuzz` library with `token_set_ratio` scoring:

1. Amazon and Walmart DataFrames are separated from the unified Silver dataset.
2. For each Amazon product title, the algorithm finds the best-matching Walmart title.
3. Only matches with a similarity score ≥ 80% are retained.
4. A Gold DataFrame is produced with: `amazon_title`, `walmart_title`, `match_score`, `amazon_price`, `walmart_price`, and `price_difference`.

**Why `token_set_ratio`?** Unlike simple Levenshtein distance, token-set ratio ignores word order and handles partial matches — critical when "HP Pavilion 15.6" Laptop" on Amazon matches "HP Pavilion 15-eg2000, 15.6" on Walmart.

### Analytics Dashboard

The `dashboard.py` Streamlit application provides an interactive, executive-friendly interface:

- **KPI Row:** Total matched products, count of Amazon wins, count of Walmart wins, average price difference.
- **Donut Chart:** Win-rate distribution (Amazon vs Walmart vs Tie).
- **Scatter Plot:** Amazon price vs Walmart price with a diagonal parity line — points below the line mean Amazon is cheaper.
- **Filterable Data Table:** Brand extraction from titles, single-select dropdowns for brand and cheaper-store filtering, color-coded rows (dark orange for Amazon wins, dark blue for Walmart wins).

![Dashboard Screenshot](link_here)

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Cloud Storage** | AWS S3 | Bronze, Silver, and Gold data layers |
| **API Integration** | RapidAPI, `requests` | Amazon, Walmart, and Target product data |
| **Data Processing** | `pandas`, `pyarrow`, `fastparquet` | ETL transformations, Parquet I/O |
| **Entity Resolution** | `thefuzz`, `python-Levenshtein` | Fuzzy product matching across stores |
| **Visualization** | `streamlit`, `plotly` | Interactive dashboards and charts |
| **Infrastructure** | `boto3`, `s3fs` | S3 client operations and filesystem access |
| **Configuration** | `python-dotenv` | Environment variable management |

---

## How to Run Locally

### Prerequisites

- Python 3.10+
- AWS account with S3 buckets created (Bronze and Silver)
- RapidAPI account with access to Amazon, Walmart, and Target data APIs
- Git

### Step 1: Clone the Repository

```bash
git clone https://github.com/sikene3/Ecommerce-Dashboard.git
cd Ecommerce-Dashboard
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
source venv/bin/activate   # Linux / macOS
venv\Scripts\activate      # Windows
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root:

```env
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_REGION=eu-north-1
RAPIDAPI_KEY=your_rapidapi_key_here
BRONZE_BUCKET_NAME=ecommerce-raw-data-0503
SILVER_BUCKET_NAME=ecommerce-processed-data-0503
```

### Step 5: Run the Data Pipeline (In Order)

```bash
# 1. Ingest raw data from APIs into Bronze layer
python amazon_ingestion.py
python walmart_ingestion.py
python target_ingestion.py

# 2. Transform Bronze → Silver (unified schema)
python unified_etl.py

# 3. Entity Resolution Silver → Gold (fuzzy matching)
python gold_etl.py
```

### Step 6: Launch the Dashboard

```bash
streamlit run dashboard.py
```

Open your browser to `http://localhost:8501` to explore the Gold Layer analytics dashboard.

---

## Project Structure

```
ecommerce_data_lake/
├── .env                          # Environment variables (git-ignored)
├── requirements.txt              # Python dependencies
├── README.md                     # This file
│
├── amazon_ingestion.py           # Bronze: Amazon API → S3
├── walmart_ingestion.py          # Bronze: Walmart API → S3
├── target_ingestion.py           # Bronze: Target API → S3
│
├── unified_etl.py                # Silver: Bronze → Unified Parquet
├── process_to_silver.py          # Silver: Single-source ETL (legacy)
│
├── gold_etl.py                   # Gold: Entity Resolution & Matching
│
└── dashboard.py                  # Streamlit Analytics Dashboard
```

---

## Why This Architecture Wins

1. **Separation of Concerns:** Each layer (Bronze/Silver/Gold) has a single responsibility. Ingestion failures never corrupt cleaned data. Schema changes in Silver don't break the dashboard.

2. **Cost-Optimized:** S3 storage is pennies per GB. Parquet compression reduces storage by 70-90% vs raw JSON. Serverless means zero cost when idle.

3. **Audit-Ready:** Raw Bronze data is never modified — every transformation is reproducible from source. Timestamped keys provide a full historical trail.

4. **Extensible:** Adding a new retailer (e.g., Best Buy, eBay) requires only a new ingestion script and a column mapping in the unified ETL. The Gold layer and dashboard work without modification.

5. **Production-Ready Logging:** Every script uses structured `logging` with timestamps and severity levels — ready for CloudWatch integration in a deployed environment.

---

*Built with precision. Designed for scale. Ready for business.*
