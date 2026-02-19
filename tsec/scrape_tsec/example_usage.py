"""
Example usage of the election scraper in Jupyter notebook.

This shows the correct way to run the scraper with proper setup.
"""

# ============================================================================
# SETUP: Run this first
# ============================================================================

# Install dependencies if needed
# !pip install pandas requests beautifulsoup4

import sys
from pathlib import Path

# Add the directory containing election_scraper to path (if needed)
# sys.path.insert(0, str(Path.cwd()))

# Import the scraper
from election_scraper import main, parse_all_html_files, aggregate_results


# ============================================================================
# EXAMPLE 1: Just Parse Existing HTML Files (No Scraping)
# ============================================================================

print("=" * 70)
print("Example 1: Parse existing HTML files")
print("=" * 70)

# This assumes you already have HTML files in output/html/
df = parse_all_html_files()

if not df.empty:
    print(f"\n✓ Loaded {len(df)} records")
    print(f"\nDataFrame shape: {df.shape}")
    print(f"\nColumns: {df.columns.tolist()}")
    print(f"\nFirst 10 rows:\n{df.head(10)}")
    print(f"\nData types:\n{df.dtypes}")
    print(f"\nBasic stats:\n{df.describe()}")
else:
    print("✗ No HTML files found to parse")


# ============================================================================
# EXAMPLE 2: Full Pipeline (Scrape + Parse + Export)
# ============================================================================

# Uncomment below to actually scrape (requires valid districts/ULBs JSON)

"""
print("\n" + "=" * 70)
print("Example 2: Full pipeline with scraping")
print("=" * 70)

results = main(
    year=2026,
    election_for="ULB",
    scrape=True,    # Fetch new HTML from TSEC
    parse=True,     # Parse HTML to candidates
    export=True     # Save to CSV/JSON/Excel
)

# Access results
df = results["candidates_df"]
stats = results["stats"]

if not df.empty:
    print(f"\n✓ Processed {len(df)} candidates")
    print(f"\nAggregate Statistics:")
    print(stats)
"""


# ============================================================================
# EXAMPLE 3: Data Analysis & Filtering
# ============================================================================

print("\n" + "=" * 70)
print("Example 3: Data Analysis")
print("=" * 70)

if not df.empty:
    # Top parties by candidate count
    print("\nTop 5 parties by candidates:")
    print(df["party"].value_counts().head())
    
    # Top vote-getters
    print("\nTop 10 candidates by votes:")
    print(df.nlargest(10, "votes")[["candidate_name", "party", "votes", "ward_id"]])
    
    # Votes by party
    print("\nTotal votes by party:")
    print(df.groupby("party")["votes"].sum().sort_values(ascending=False).head())
    
    # Wards with most candidates
    print("\nWards with most candidates:")
    print(df["ward_id"].value_counts().head())
    
    # Filter by party
    print("\nCandidates from party 'TRS' (if exists):")
    trs_candidates = df[df["party"] == "TRS"]
    if not trs_candidates.empty:
        print(trs_candidates[["candidate_name", "votes", "ward_id"]].head())


# ============================================================================
# EXAMPLE 4: Save Filtered Results
# ============================================================================

print("\n" + "=" * 70)
print("Example 4: Export filtered results")
print("=" * 70)

if not df.empty:
    # Save only top vote-getters
    top_candidates = df.nlargest(100, "votes")
    top_candidates.to_csv("top_100_candidates.csv", index=False)
    print("✓ Saved top 100 candidates to top_100_candidates.csv")
    
    # Save by party
    for party in df["party"].unique()[:5]:  # First 5 parties
        party_df = df[df["party"] == party]
        party_df.to_csv(f"{party}_candidates.csv", index=False)
        print(f"✓ Saved {len(party_df)} {party} candidates")


# ============================================================================
# EXAMPLE 5: Aggregate Statistics
# ============================================================================

print("\n" + "=" * 70)
print("Example 5: Aggregate Statistics")
print("=" * 70)

if not df.empty:
    stats = aggregate_results(df)
    
    print(f"\nTotal candidates: {stats.get('total_candidates', 0)}")
    print(f"Total votes cast: {stats.get('total_votes_cast', 0):,}")
    print(f"Unique districts: {stats.get('unique_districts', 0)}")
    print(f"Unique ULBs: {stats.get('unique_ulbs', 0)}")
    print(f"Unique wards: {stats.get('unique_wards', 0)}")
    print(f"Unique parties: {stats.get('unique_parties', 0)}")
    
    top_parties = stats.get('top_parties', {})
    if top_parties:
        print("\nTop parties:")
        for party, count in top_parties.items():
            print(f"  {party}: {count} candidates")
