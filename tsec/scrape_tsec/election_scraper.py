"""
Election results scraper for TSEC (Telangana State Election Commission).
Scrapes and parses election ward-wise candidate results.
"""

import json
import logging
import time
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, asdict

import pandas as pd
import requests
from bs4 import BeautifulSoup

# ============================================================================
# Configuration
# ============================================================================

class Config:
    """Application configuration."""
    
    # Paths - handle both script and notebook environments
    try:
        BASE_DIR = Path(__file__).parent
    except NameError:
        # Running in Jupyter notebook
        BASE_DIR = Path.cwd()
    
    BASE_PATH = BASE_DIR / "data"
    DISTRICTS_FILE = BASE_PATH / "districts_2026.json"
    ULBS_FILE = BASE_PATH / "ulbs_2026.json"
    OUTPUT_DIR = BASE_DIR / "output"
    HTML_OUTPUT_DIR = OUTPUT_DIR / "html"
    RESULTS_OUTPUT_DIR = OUTPUT_DIR / "results"
    
    # TSEC API endpoints (actual working URLs)
    BOOTSTRAP_URL = "https://tsec.gov.in/knowPRUrban.do"
    SCRAPE_URL = "https://tsec.gov.in/knowPRUrban.se"
    
    # HTTP configuration
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://tsec.gov.in/knowPRUrban.do"
    }
    TIMEOUT = 30
    RATE_LIMIT_DELAY = 1.5
    
    # Scraping parameters
    WARD_ID = "0"
    TYPE_OF_REPORT = "A"
    KNOW_YOUR = "WM"


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure and return logger."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    return logging.getLogger(__name__)


logger = setup_logging()


# ============================================================================
# Data Models
# ============================================================================

@dataclass
class Candidate:
    """Candidate record."""
    ward_id: str
    candidate_name: str
    party: str
    votes: int
    status: Optional[str] = None
    district_id: Optional[str] = None
    ulb_id: Optional[str] = None
    year: Optional[int] = None
    election_for: Optional[str] = None
    
    def to_dict(self):
        return asdict(self)


# ============================================================================
# Utility Functions
# ============================================================================

def load_json(path: Path) -> dict | list:
    """Load JSON file."""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(data, path: Path) -> None:
    """Save data to JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def normalize_district_id(value) -> Optional[str]:
    """Normalize district ID (remove leading zeros)."""
    if value is None:
        return None
    try:
        return str(int(str(value).strip()))
    except (ValueError, AttributeError):
        logger.warning(f"Could not normalize district_id: {value}")
        return None


# ============================================================================
# Session Management
# ============================================================================

class SessionManager:
    """Manages HTTP session with bootstrap and connection pooling."""
    
    _session: Optional[requests.Session] = None
    
    @classmethod
    def bootstrap(cls) -> requests.Session:
        """Initialize session by visiting the main page."""
        session = requests.Session()
        session.headers.update(Config.HEADERS)
        
        try:
            logger.info(f"Bootstrapping session from {Config.BOOTSTRAP_URL}")
            response = session.get(
                Config.BOOTSTRAP_URL,
                headers=Config.HEADERS,
                timeout=Config.TIMEOUT
            )
            response.raise_for_status()
            logger.info("Session bootstrapped successfully")
        except requests.RequestException as e:
            logger.error(f"Failed to bootstrap session: {e}")
            raise
        
        cls._session = session
        return session
    
    @classmethod
    def get_session(cls) -> requests.Session:
        """Get session, bootstrap if needed."""
        if cls._session is None:
            cls.bootstrap()
        return cls._session
    
    @classmethod
    def close(cls) -> None:
        """Close session."""
        if cls._session:
            cls._session.close()
            cls._session = None
            logger.info("Session closed")


# ============================================================================
# Web Scraping
# ============================================================================

def fetch_ulb_html(
    year: int,
    election_for: str,
    district_id: str,
    ulb_id: str
) -> str:
    """
    Fetch raw HTML for a specific ULB election results.
    
    Args:
        year: Election year
        election_for: Type of election (e.g., "ULB")
        district_id: District identifier
        ulb_id: ULB identifier
        
    Returns:
        Raw HTML response
        
    Raises:
        ValueError: If response is invalid
        requests.RequestException: If request fails
    """
    session = SessionManager.get_session()
    
    payload = {
        "mode": "getULBWMDetails",
        "property(knowYour)": Config.KNOW_YOUR,
        "property(year)": str(year),
        "property(electionFor)": election_for,
        "property(district_id)": district_id,
        "property(ulb_id)": ulb_id,
        "property(ward_id)": Config.WARD_ID,
        "property(typeOfReport)": Config.TYPE_OF_REPORT
    }
    
    logger.debug(
        f"Fetching: district={district_id}, ulb={ulb_id}, year={year}"
    )
    
    try:
        response = session.post(
            Config.SCRAPE_URL,
            data=payload,
            headers=Config.HEADERS,
            timeout=Config.TIMEOUT
        )
        response.raise_for_status()
    except requests.RequestException as e:
        raise requests.RequestException(
            f"Failed to fetch district={district_id}, ulb={ulb_id}: {e}"
        )
    
    html = response.text
    
    # Validate response
    if not html or len(html) < 100:
        raise ValueError(f"Empty or very short response (length: {len(html)})")
    
    soup = BeautifulSoup(html, "html.parser")
    
    # Check for error indicators
    if "No Records Found" in html or "No records found" in html:
        raise ValueError("Server returned: No Records Found")
    
    # Check for expected table
    if soup.find("table", {"id": "GridView1"}) is None:
        raise ValueError("Expected table (GridView1) not found in response")
    
    return html


def save_html(
    html: str,
    district_id: str,
    ulb_id: str,
    output_dir: Path = Config.HTML_OUTPUT_DIR
) -> Path:
    """Save raw HTML to file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = output_dir / f"district_{district_id}_ulb_{ulb_id}.html"
    file_path.write_text(html, encoding="utf-8")
    
    return file_path


def scrape_all_ulbs(
    ulbs_by_district: dict[str, list[dict]],
    year: int,
    election_for: str
) -> dict:
    """
    Scrape HTML for all ULBs.
    
    Args:
        ulbs_by_district: Mapping of district_id to ULB records
        year: Election year
        election_for: Type of election
        
    Returns:
        Dictionary with scrape statistics
    """
    stats = {
        "total_ulbs": 0,
        "successful": 0,
        "failed": 0,
        "errors": []
    }
    
    total_ulbs = sum(len(u) for u in ulbs_by_district.values())
    logger.info(f"Starting scrape of {total_ulbs} ULBs")
    
    for district_id, ulbs in ulbs_by_district.items():
        for ulb in ulbs:
            ulb_id = ulb["ulb_id"]
            stats["total_ulbs"] += 1
            
            try:
                html = fetch_ulb_html(
                    year=year,
                    election_for=election_for,
                    district_id=district_id,
                    ulb_id=ulb_id
                )
                
                path = save_html(html, district_id, ulb_id)
                logger.info(f"✓ Saved: {path}")
                stats["successful"] += 1
                
                time.sleep(Config.RATE_LIMIT_DELAY)
                
            except Exception as e:
                stats["failed"] += 1
                error_msg = f"district={district_id}, ulb={ulb_id}: {str(e)}"
                stats["errors"].append(error_msg)
                logger.warning(f"✗ Failed: {error_msg}")
    
    logger.info(
        f"Scrape complete - Success: {stats['successful']}, "
        f"Failed: {stats['failed']}"
    )
    return stats


# ============================================================================
# HTML Parsing
# ============================================================================

def parse_ulb_html(
    html: str,
    district_id: Optional[str] = None,
    ulb_id: Optional[str] = None,
    year: Optional[int] = None,
    election_for: Optional[str] = None
) -> list[Candidate]:
    """
    Parse election results from ULB HTML.
    
    Extracts ward-wise candidate information including:
    - Ward ID
    - Candidate names
    - Party affiliation
    - Vote counts
    - Status (elected, etc.)
    
    Args:
        html: HTML content
        district_id: District identifier (added to records)
        ulb_id: ULB identifier (added to records)
        year: Election year (added to records)
        election_for: Type of election (added to records)
        
    Returns:
        List of Candidate objects
        
    Raises:
        ValueError: If HTML structure is invalid
    """
    soup = BeautifulSoup(html, "html.parser")
    
    # Find the GridView table
    table = soup.find("table", {"id": "GridView1"})
    if not table:
        raise ValueError("GridView1 table not found")
    
    rows = table.find_all("tr")
    if len(rows) < 2:
        raise ValueError(f"Table has only {len(rows)} rows (expected header + data)")
    
    candidates = []
    current_ward_id = None
    
    for row in rows:
        tds = row.find_all("td")
        
        if not tds:
            continue
        
        # Ward summary row (has colspan)
        if tds[0].has_attr("colspan"):
            try:
                text = tds[0].get_text(strip=True)
                # Extract ward ID from text like: "WARD Name : Ward Name, WARD No : 1"
                if "WARD No :" in text:
                    current_ward_id = text.split("WARD No :")[1].strip()
                elif "WARD Name :" in text:
                    current_ward_id = text.split("WARD Name :")[1].split(",")[0].strip()
                else:
                    current_ward_id = text
                
                logger.debug(f"Parsed ward: {current_ward_id}")
            except Exception as e:
                logger.warning(f"Could not parse ward summary row: {text}, error: {e}")
                continue
        
        # Candidate row (should have specific number of columns)
        elif len(tds) >= 4 and current_ward_id:
            try:
                # Extract candidate data
                # Column indices may vary, but typically:
                # 0: Sl.No, 1: Candidate Name, 2: Party, 3: Votes, 4: Status
                
                candidate_name = tds[1].text.strip() if len(tds) > 1 else ""
                party = tds[2].text.strip() if len(tds) > 2 else ""
                votes_str = tds[3].text.strip() if len(tds) > 3 else "0"
                status = tds[4].text.strip() if len(tds) > 4 else None
                
                # Clean votes
                try:
                    votes = int(votes_str.replace(",", "").strip())
                except (ValueError, AttributeError):
                    logger.debug(f"Could not parse votes: {votes_str}")
                    votes = 0
                
                if candidate_name:  # Only add if we have a name
                    candidate = Candidate(
                        ward_id=current_ward_id,
                        candidate_name=candidate_name,
                        party=party,
                        votes=votes,
                        status=status if status else None,
                        district_id=district_id,
                        ulb_id=ulb_id,
                        year=year,
                        election_for=election_for
                    )
                    candidates.append(candidate)
            
            except Exception as e:
                logger.warning(f"Could not parse candidate row: {e}")
                continue
    
    logger.info(f"Parsed {len(candidates)} candidates from HTML")
    return candidates


def parse_all_html_files(
    html_dir: Path = Config.HTML_OUTPUT_DIR
) -> pd.DataFrame:
    """
    Parse all HTML files in directory and return combined DataFrame.
    
    Args:
        html_dir: Directory containing HTML files
        
    Returns:
        DataFrame with all candidates
    """
    all_candidates = []
    file_count = 0
    error_count = 0
    
    html_files = list(html_dir.glob("*.html"))
    logger.info(f"Parsing {len(html_files)} HTML files from {html_dir}")
    
    if not html_files:
        logger.warning(f"No HTML files found in {html_dir}")
        return pd.DataFrame()
    
    for html_file in html_files:
        try:
            # Extract IDs from filename: district_{district_id}_ulb_{ulb_id}.html
            parts = html_file.stem.split("_")
            district_id = parts[1] if len(parts) > 1 else None
            ulb_id = parts[3] if len(parts) > 3 else None
            
            html = html_file.read_text(encoding="utf-8")
            candidates = parse_ulb_html(
                html,
                district_id=district_id,
                ulb_id=ulb_id
            )
            all_candidates.extend(candidates)
            file_count += 1
            
        except Exception as e:
            error_count += 1
            logger.warning(f"Error parsing {html_file.name}: {e}")
    
    logger.info(
        f"Parsed {file_count} files, {error_count} errors, "
        f"{len(all_candidates)} total candidates"
    )
    
    # Convert to DataFrame
    df = pd.DataFrame([c.to_dict() for c in all_candidates])
    
    if not df.empty:
        # Ensure proper data types
        df["votes"] = pd.to_numeric(df["votes"], errors="coerce").fillna(0).astype(int)
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
    
    return df


# ============================================================================
# Data Processing & Export
# ============================================================================

def aggregate_results(df: pd.DataFrame) -> dict:
    """
    Compute aggregate statistics from results.
    
    Args:
        df: Candidates DataFrame
        
    Returns:
        Dictionary with aggregation stats
    """
    if df.empty:
        return {}
    
    agg = {
        "total_candidates": len(df),
        "total_votes_cast": int(df["votes"].sum()),
        "unique_districts": df["district_id"].nunique() if "district_id" in df.columns else 0,
        "unique_ulbs": df["ulb_id"].nunique() if "ulb_id" in df.columns else 0,
        "unique_wards": df["ward_id"].nunique() if "ward_id" in df.columns else 0,
        "unique_parties": df["party"].nunique() if "party" in df.columns else 0,
        "top_parties": (
            df["party"].value_counts().head(5).to_dict()
            if "party" in df.columns else {}
        )
    }
    
    return agg


def export_results(
    df: pd.DataFrame,
    output_dir: Path = Config.RESULTS_OUTPUT_DIR
) -> dict:
    """
    Export results to multiple formats.
    
    Args:
        df: Candidates DataFrame
        output_dir: Output directory
        
    Returns:
        Dictionary with export paths
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    exports = {}
    
    # CSV export
    csv_path = output_dir / "candidates.csv"
    df.to_csv(csv_path, index=False)
    exports["csv"] = str(csv_path)
    logger.info(f"Exported CSV: {csv_path}")
    
    # JSON export
    json_path = output_dir / "candidates.json"
    df.to_json(json_path, orient="records", indent=2)
    exports["json"] = str(json_path)
    logger.info(f"Exported JSON: {json_path}")
    
    # Excel export (if openpyxl available)
    try:
        excel_path = output_dir / "candidates.xlsx"
        df.to_excel(excel_path, index=False)
        exports["excel"] = str(excel_path)
        logger.info(f"Exported Excel: {excel_path}")
    except ImportError:
        logger.warning("openpyxl not installed, skipping Excel export")
    
    # Summary stats
    stats = aggregate_results(df)
    stats_path = output_dir / "summary_stats.json"
    save_json(stats, stats_path)
    exports["stats"] = str(stats_path)
    logger.info(f"Exported stats: {stats_path}")
    
    return exports


# ============================================================================
# District & ULB Loading
# ============================================================================

def build_ulbs_by_district(ulbs: list[dict]) -> dict[str, list[dict]]:
    """Group ULBs by district ID."""
    ulbs_by_district = {}
    
    for ulb in ulbs:
        district_id = normalize_district_id(ulb.get("district_id"))
        if district_id is None:
            continue
        
        ulbs_by_district.setdefault(district_id, []).append(ulb)
    
    return ulbs_by_district


def load_and_process_districts() -> tuple[list[dict], dict[str, list[dict]]]:
    """Load and validate district/ULB data."""
    logger.info(f"Loading districts from {Config.DISTRICTS_FILE}")
    districts = load_json(Config.DISTRICTS_FILE)
    
    logger.info(f"Loading ULBs from {Config.ULBS_FILE}")
    ulbs = load_json(Config.ULBS_FILE)
    
    logger.info(f"Loaded {len(districts)} districts and {len(ulbs)} ULBs")
    
    ulbs_by_district = build_ulbs_by_district(ulbs)
    logger.info(f"Grouped ULBs into {len(ulbs_by_district)} districts")
    
    return districts, ulbs_by_district


# ============================================================================
# Main Pipeline
# ============================================================================

def main(
    year: int = 2026,
    election_for: str = "ULB",
    scrape: bool = False,
    parse: bool = True,
    export: bool = True
) -> dict:
    """
    Run the complete election data pipeline.
    
    Args:
        year: Election year
        election_for: Type of election
        scrape: Whether to fetch new HTML data
        parse: Whether to parse HTML files
        export: Whether to export results
        
    Returns:
        Dictionary with pipeline results
    """
    logger.info("=" * 70)
    logger.info("Election Data Pipeline")
    logger.info("=" * 70)
    
    results = {
        "scrape": None,
        "candidates_df": None,
        "exports": None,
        "stats": None
    }
    
    try:
        # Load districts and ULBs
        districts, ulbs_by_district = load_and_process_districts()
        
        # Scrape if requested
        if scrape:
            logger.info("=" * 70)
            logger.info("Step 1: Scraping")
            logger.info("=" * 70)
            scrape_stats = scrape_all_ulbs(ulbs_by_district, year, election_for)
            results["scrape"] = scrape_stats
        
        # Parse HTML files
        if parse:
            logger.info("=" * 70)
            logger.info("Step 2: Parsing")
            logger.info("=" * 70)
            df = parse_all_html_files()
            results["candidates_df"] = df
            
            # Display sample
            if not df.empty:
                logger.info(f"\nDataFrame shape: {df.shape}")
                logger.info(f"\nFirst 5 rows:\n{df.head()}")
                
                # Export results
                if export:
                    logger.info("=" * 70)
                    logger.info("Step 3: Exporting")
                    logger.info("=" * 70)
                    exports = export_results(df)
                    results["exports"] = exports
                    
                    stats = aggregate_results(df)
                    results["stats"] = stats
                    logger.info(f"\nAggregate Stats:\n{json.dumps(stats, indent=2)}")
        
        logger.info("=" * 70)
        logger.info("Pipeline completed successfully")
        logger.info("=" * 70)
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}", exc_info=True)
        raise
    finally:
        SessionManager.close()
    
    return results


if __name__ == "__main__":
    # Run pipeline
    # Set scrape=True to fetch new data
    # Set parse=True to parse HTML files
    # Set export=True to save results
    results = main(
        year=2026,
        election_for="ULB",
        scrape=False,  # Change to True to scrape
        parse=True,
        export=True
    )
