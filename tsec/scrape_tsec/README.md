# Election Scraper for TSEC

A robust Python module for scraping and parsing Telangana State Election Commission (TSEC) election results.

## Features

✅ **Session Management** - Proper bootstrap and connection pooling  
✅ **Rate Limiting** - Respectful scraping with delays  
✅ **Error Handling** - Graceful failure with detailed logging  
✅ **Data Validation** - Validates responses before parsing  
✅ **Flexible Export** - CSV, JSON, Excel formats  
✅ **Jupyter Compatible** - Works in notebooks and scripts  

## Installation

### 1. Install Dependencies

```bash
pip install pandas requests beautifulsoup4
```

Optional (for Excel export):
```bash
pip install openpyxl
```

### 2. Prepare Data Files

Create a `data/` directory with:
- `districts_2026.json` - District information
- `ulbs_2026.json` - Urban Local Body information

Example format:
```json
[
  {
    "district_id": "1",
    "district_name": "Adilabad",
    "ulb_id": "1",
    "ulb_name": "Adilabad"
  }
]
```

## Usage

### Option 1: Parse Existing HTML Files (Recommended for testing)

```python
from election_scraper import parse_all_html_files, aggregate_results

# Parse all HTML files in output/html/
df = parse_all_html_files()

print(f"Loaded {len(df)} records")
print(df.head())

# Get statistics
stats = aggregate_results(df)
print(stats)
```

### Option 2: Full Pipeline (Scrape + Parse + Export)

```python
from election_scraper import main

# Run complete pipeline
results = main(
    year=2026,
    election_for="ULB",
    scrape=True,    # Fetch new data from TSEC
    parse=True,     # Parse HTML to candidates
    export=True     # Save results
)

# Access results
df = results["candidates_df"]
stats = results["stats"]
exports = results["exports"]  # Paths to saved files

print(f"Total candidates: {stats['total_candidates']}")
```

### Option 3: Step-by-Step

```python
from election_scraper import (
    SessionManager,
    fetch_ulb_html,
    save_html,
    parse_ulb_html
)

# 1. Scrape a single ULB
html = fetch_ulb_html(
    year=2026,
    election_for="ULB",
    district_id="1",
    ulb_id="1"
)

# 2. Save HTML
path = save_html(html, "1", "1")

# 3. Parse HTML
candidates = parse_ulb_html(html, district_id="1", ulb_id="1")

# 4. Close session
SessionManager.close()
```

## Data Structure

The scraper returns a Pandas DataFrame with these columns:

| Column | Type | Description |
|--------|------|-------------|
| ward_id | str | Ward identifier |
| candidate_name | str | Name of candidate |
| party | str | Political party |
| votes | int | Votes received |
| status | str | Election status (e.g., "Elected") |
| district_id | str | District identifier |
| ulb_id | str | ULB identifier |
| year | int | Election year |
| election_for | str | Type of election |

## Configuration

Edit the `Config` class to customize:

```python
class Config:
    # Paths
    BASE_DIR = Path.cwd()  # Working directory
    HTML_OUTPUT_DIR = Path("output/html")  # Where to save HTML
    RESULTS_OUTPUT_DIR = Path("output/results")  # Where to save results
    
    # TSEC endpoints
    BOOTSTRAP_URL = "https://tsec.gov.in/knowPRUrban.do"
    SCRAPE_URL = "https://tsec.gov.in/knowPRUrban.se"
    
    # Scraping
    TIMEOUT = 30  # Request timeout in seconds
    RATE_LIMIT_DELAY = 1.5  # Delay between requests
```

## Logging

The module logs all operations. Control log level:

```python
import logging
from election_scraper import logger

# Set log level
logger.setLevel(logging.DEBUG)
```

## Jupyter Notebook Usage

The module automatically detects if running in a notebook and adjusts paths accordingly.

```python
# In a Jupyter cell
from election_scraper import parse_all_html_files

df = parse_all_html_files()
df.head()
```

## Error Handling

The module provides detailed error messages:

```python
try:
    results = main(scrape=True)
except FileNotFoundError as e:
    print(f"Data file not found: {e}")
except ValueError as e:
    print(f"Invalid data: {e}")
except requests.RequestException as e:
    print(f"Network error: {e}")
```

## Output Files

After running the pipeline, check:

```
output/
├── html/                     # Raw HTML files
│   ├── district_1_ulb_1.html
│   └── district_2_ulb_5.html
└── results/
    ├── candidates.csv       # All candidates
    ├── candidates.json      # JSON format
    ├── candidates.xlsx      # Excel format
    └── summary_stats.json   # Aggregate statistics
```

## Performance

- **Single ULB**: ~2 seconds (including rate limiting)
- **100 ULBs**: ~3 minutes (with 1.5s delays)
- **Parsing**: Fast (depends on file size)

## Troubleshooting

### `FileNotFoundError: File not found: data/districts_2026.json`

Create the `data/` directory with required JSON files.

### `NameError: name '__file__' is not defined`

This happens in Jupyter notebooks. The module now handles this automatically.

### `ValueError: Expected table (GridView1) not found`

The HTML structure changed or the ULB has no data. Check the response manually:

```python
html = fetch_ulb_html(year=2026, election_for="ULB", 
                      district_id="1", ulb_id="1")
print(html[:500])  # Print first 500 chars
```

### Empty DataFrame after parsing

- Check if HTML files exist in `output/html/`
- Verify HTML files contain GridView1 table
- Check logs for parsing errors

## Examples

See `example_usage.py` for complete examples including:
- Parsing existing files
- Running full pipeline
- Data analysis and filtering
- Exporting results
- Aggregating statistics

## License

This tool is for educational purposes. Respect TSEC's terms of service when scraping.

## Contributing

Issues and improvements welcome!
