#!/usr/bin/env python3
"""
Master script to run all chart generation scripts in the charts folder.
All outputs are saved to the 'results' folder within the charts directory.
"""

import sys
import subprocess
import traceback
from pathlib import Path
from datetime import datetime
from typing import Tuple

# Get the directory where this script is located
SCRIPT_DIR = Path(__file__).parent
RESULTS_DIR = SCRIPT_DIR / "results"

# List of all chart scripts to run
CHART_SCRIPTS = [
    "create_nested_pie_charts.py",
    "create_multidate_violin_plots.py",
    "create_multidate_pca_tsne_scatter.py",
    "create_multidate_boxplots.py",
    "create_full_feature_correlations.py",
]


def run_script(script_name: str) -> Tuple[bool, str]:
    """
    Run a chart generation script and return success status and output message.
    
    Args:
        script_name: Name of the Python script to run
        
    Returns:
        Tuple of (success: bool, message: str)
    """
    script_path = SCRIPT_DIR / script_name
    
    if not script_path.exists():
        return False, f"Script not found: {script_name}"
    
    print(f"\n{'='*80}")
    print(f"Running: {script_name}")
    print(f"{'='*80}")
    
    try:
        # Run the script and capture output
        result = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(SCRIPT_DIR),
            capture_output=True,
            text=True,
            timeout=600  # 10 minute timeout per script
        )
        
        # Print stdout and stderr
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr, file=sys.stderr)
        
        if result.returncode == 0:
            return True, f"Successfully completed: {script_name}"
        else:
            return False, f"Script failed with exit code {result.returncode}: {script_name}"
            
    except subprocess.TimeoutExpired:
        return False, f"Script timed out after 10 minutes: {script_name}"
    except Exception as e:
        return False, f"Error running {script_name}: {str(e)}\n{traceback.format_exc()}"


def main():
    """Main function to run all chart scripts."""
    print("="*80)
    print("PLANT ANALYSIS - CHART GENERATION MASTER SCRIPT")
    print("="*80)
    print(f"Script directory: {SCRIPT_DIR}")
    print(f"Results directory: {RESULTS_DIR}")
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    # Create results directory if it doesn't exist
    RESULTS_DIR.mkdir(exist_ok=True)
    
    # Track results
    results = []
    successful = []
    failed = []
    
    # Run each script
    for script in CHART_SCRIPTS:
        success, message = run_script(script)
        results.append((script, success, message))
        
        if success:
            successful.append(script)
            print(f"✓ {message}")
        else:
            failed.append(script)
            print(f"✗ {message}")
    
    # Print summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Total scripts: {len(CHART_SCRIPTS)}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    print(f"End time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    if successful:
        print("\n✓ Successfully completed scripts:")
        for script in successful:
            print(f"  - {script}")
    
    if failed:
        print("\n✗ Failed scripts:")
        for script in failed:
            print(f"  - {script}")
        print("\nCheck the output above for error details.")
    
    print(f"\nAll outputs saved to: {RESULTS_DIR}")
    print("="*80)
    
    # Exit with error code if any script failed
    if failed:
        sys.exit(1)
    else:
        print("\n✓ All charts generated successfully!")
        sys.exit(0)


if __name__ == "__main__":
    main()

